"""应用控制器：把选区框、主面板、OCR 线程、翻译线程与配置串起来。"""
from __future__ import annotations

import copy
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QPoint, QRect, QStandardPaths, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QDialog, QFileDialog

from .config import (
    AppConfig,
    DIRECTIONS,
    ENGINES,
    load_config,
    local_model_status,
    save_config,
)
from .exporting import (
    cards_to_clipboard,
    cards_to_export,
    default_export_name,
)
from .pipeline import OcrWorker, TranslateWorker
from .screen_utils import qimage_to_bgr
from .subtitle_tracker import SubtitleTracker, TrackerEvent
from .translator import resolve_direction
from ui.overlay import SelectionOverlay
from ui.panel import TranslationPanel
from ui.settings_dialog import SettingsDialog


class AppController(QObject):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.cfg: AppConfig = load_config()
        self._quitting = False
        self._running = False
        self._ocr_ready = False
        self._ocr_busy = False
        self._ocr_frames = 0
        self._ocr_last_ms = 0
        self._job_seq = 0
        self._last_error_toast = 0.0
        self._last_grab_fail_toast = 0.0

        self._cards: dict[int, dict] = {}
        self.tracker = SubtitleTracker(self.cfg.stable_ms, self.cfg.disappear_ms)

        # ---- UI ----
        self.panel = TranslationPanel(self.cfg)
        self.overlay = SelectionOverlay(
            self._initial_overlay_rect(), locked=self.cfg.overlay_locked
        )
        self.overlay.clamp_into_any_screen()

        # ---- 工作线程 ----
        self.ocr_worker = OcrWorker(self.cfg.min_score)
        self._connect_ocr(self.ocr_worker)
        self.trans_worker = TranslateWorker()
        self.trans_worker.done.connect(self._on_trans_done)
        self.trans_worker.failed.connect(self._on_trans_failed)

        # ---- 抓屏定时器 ----
        self._timer = QTimer(self)
        self._timer.setInterval(self.cfg.interval_ms)
        self._timer.timeout.connect(self._on_tick)

        self._connect_ui()

    # ------------------------------------------------------------------ 初始化
    def _connect_ui(self) -> None:
        self.overlay.toggleRequested.connect(self.toggle_running)
        self.overlay.clearRequested.connect(self.clear_all)
        self.overlay.closeRequested.connect(self.quit)
        self.overlay.lockChanged.connect(self._on_lock_changed)
        self.overlay.rectCommitted.connect(self._on_rect_committed)

        self.panel.toggleRequested.connect(self.toggle_running)
        self.panel.clearRequested.connect(self.clear_all)
        self.panel.exportRequested.connect(self.export_history)
        self.panel.copyAllRequested.connect(self.copy_all)
        self.panel.directionChanged.connect(self._on_direction_changed)
        self.panel.settingsRequested.connect(self.open_settings)
        self.panel.retryRequested.connect(self.retry_item)
        self.panel.closeRequested.connect(self.quit)
        self.panel.pinChanged.connect(self._on_pin_changed)

    def _connect_ocr(self, worker: OcrWorker) -> None:
        worker.ready.connect(self._on_ocr_ready)
        worker.failed.connect(self._on_ocr_failed)
        worker.result.connect(self._on_ocr_result)

    def _initial_overlay_rect(self) -> QRect:
        rect = self.cfg.overlay_rect
        if rect and len(rect) == 4:
            candidate = QRect(*[int(v) for v in rect])
            if candidate.width() >= 100 and candidate.height() >= 30:
                for screen in QGuiApplication.screens():
                    inter = screen.geometry().intersected(candidate)
                    if inter.width() >= 100 and inter.height() >= 30:
                        return candidate
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        w = min(760, max(360, int(avail.width() * 0.5)))
        h = 112
        x = avail.center().x() - w // 2
        y = avail.top() + int(avail.height() * 0.74)
        return QRect(x, y, w, h)

    def start(self) -> None:
        self.panel.restore_geometry(self.cfg.panel_geometry)
        self.overlay.show()
        self.panel.show()
        self.ocr_worker.start()
        self.trans_worker.start()
        self.overlay.set_state("idle")
        self.panel.set_running(False)
        self.panel.set_state("idle")
        self.panel.set_engine_chip(self.cfg.engine)
        self.panel.set_font_size(self.cfg.font_size)
        self.panel.set_pinned(self.cfg.panel_on_top)
        self.panel.set_detail("正在加载本机识别模型…")
        self.overlay.raise_()

    # ------------------------------------------------------------------ 抓屏
    def _grab(self, rect: QRect) -> np.ndarray | None:
        try:
            screen = QGuiApplication.screenAt(rect.center()) or QGuiApplication.primaryScreen()
            if screen is None:
                return None
            sg = screen.geometry()
            inter = rect.intersected(sg)
            if inter.width() < 8 or inter.height() < 8:
                return None
            pixmap = screen.grabWindow(
                0, inter.x(), inter.y(), inter.width(), inter.height()
            )
            if pixmap.isNull():
                return None
            img = pixmap.toImage()
            if img.width() <= 0 or img.height() <= 0:
                return None
            return qimage_to_bgr(img)
        except Exception:
            return None

    def _on_tick(self) -> None:
        if not self._running or self._ocr_busy:
            return
        rect = self.overlay.sel_rect()
        frame = self._grab(rect)
        if frame is None:
            now = time.time()
            if now - self._last_grab_fail_toast > 8:
                self._last_grab_fail_toast = now
                self.panel.toast_show("抓屏失败：请把选区框移到屏幕内的视频画面上")
            return
        self._ocr_busy = True
        if not self.ocr_worker.submit(frame, time.time()):
            self._ocr_busy = False

    # ------------------------------------------------------------------ OCR 回调
    def _on_ocr_ready(self, label: str) -> None:
        self._ocr_ready = True
        if not self._running:
            self.panel.set_state("idle")
            self.overlay.set_state("idle")
            self._update_detail()

    def _on_ocr_failed(self, error: str) -> None:
        self._ocr_ready = False
        if self._running:
            self._timer.stop()
            self._running = False
            self._ocr_busy = False
        self.overlay.set_state("error")
        self.panel.set_running(False)
        self.panel.set_state("error")
        self.panel.set_detail("识别引擎不可用：" + error)
        self.panel.toast_show("OCR 引擎初始化失败：" + error[:80], 4200)

    def _on_ocr_result(self, res: dict) -> None:
        self._ocr_busy = False
        if not self._running:
            return
        self._ocr_frames += 1
        self._ocr_last_ms = int(res.get("elapsed_ms", 0))
        ts = float(res.get("ts", time.time()))
        for ev in self.tracker.feed(res.get("lines") or [], ts):
            self._handle_event(ev, ts)
        self._update_detail()

    def _update_detail(self) -> None:
        if self._running:
            self.panel.set_detail(
                f"识别 {self._ocr_last_ms} ms · 已采样 {self._ocr_frames} 帧 · 台词 {len(self._cards)} 条"
            )
        elif self._ocr_ready:
            self.panel.set_detail(f"待机 · OCR 模型就绪 · 台词 {len(self._cards)} 条")
        elif not self._quitting:
            if not self.panel.footer_left.text().startswith("识别引擎不可用"):
                self.panel.set_detail("正在加载本机识别模型…")

    # ------------------------------------------------------------------ 开始/暂停
    def toggle_running(self) -> None:
        if self._running:
            self.pause_capture()
        else:
            if not self._ocr_ready:
                self.panel.toast_show("识别引擎尚未就绪，请稍候…" if self.ocr_worker.isRunning() else "识别引擎未就绪，正在重新加载…")
                if not self.ocr_worker.isRunning():
                    self._restart_ocr()
                return
            self.start_capture()

    def _restart_ocr(self) -> None:
        self.ocr_worker = OcrWorker(self.cfg.min_score)
        self._connect_ocr(self.ocr_worker)
        self.ocr_worker.start()

    def start_capture(self) -> None:
        if self._running or not self._ocr_ready:
            return
        self._running = True
        self._ocr_busy = False
        self._ocr_frames = 0
        self._ocr_last_ms = 0
        self.overlay.set_state("running")
        self.panel.set_running(True)
        self.panel.set_state("running")
        self._timer.start(self.cfg.interval_ms)
        self._update_detail()
        self.panel.toast_show("选区框已隐身，正在监听；点「暂停监听」可重新显示并调整位置", 2600)
        # 立即触发第一帧，不用等一个间隔
        QTimer.singleShot(0, self._on_tick)

    def pause_capture(self) -> None:
        if not self._running:
            return
        self._running = False
        self._ocr_busy = False
        self._timer.stop()
        self.overlay.set_state("paused")
        self.panel.set_running(False)
        self.panel.set_state("paused")
        self._update_detail()
        self.panel.toast_show("已暂停，选区框已重新显示，可拖动或缩放调整", 2000)

    # ------------------------------------------------------------------ 台词事件
    def _handle_event(self, ev: TrackerEvent, ts: float) -> None:
        if ev.kind == "new":
            text = "\n".join(ev.lines)
            if not text or ev.item_id is None:
                return
            item = {
                "id": ev.item_id,
                "ver": 1,
                "ts": ts,
                "original": text,
                "translation": "",
                "provider": "",
                "status": "pending",
                "error": "",
            }
            self._cards[item["id"]] = item
            self.panel.add_card({"id": item["id"], "original": text, "ts": ts})
            self._enqueue(item)
            removed = self.panel.trim_cards(self.cfg.max_cards)
            for rid in removed:
                self._cards.pop(rid, None)
        elif ev.kind == "update":
            item = self._cards.get(ev.item_id or -1)
            if item is None:
                return
            text = "\n".join(ev.lines)
            if not text or text == item["original"]:
                return
            item["original"] = text
            item["ver"] += 1
            item["status"] = "pending"
            item["error"] = ""
            item["translation"] = ""
            self.panel.update_original(item["id"], text)
            self.panel.set_pending(item["id"])
            self._enqueue(item)

    def _enqueue(self, item: dict) -> None:
        self._job_seq += 1
        job = {
            "job_id": self._job_seq,
            "item_id": item["id"],
            "ver": item["ver"],
            "text": item["original"],
            "direction": self.cfg.direction,
            "config": copy.copy(self.cfg),
        }
        item["status"] = "pending"
        self.trans_worker.submit(job)

    def _on_trans_done(self, job_id: int, item_id: int, ver: int, text: str, label: str) -> None:
        item = self._cards.get(item_id)
        if item is None or item["ver"] != ver or item["status"] != "pending":
            return
        item["status"] = "done"
        item["translation"] = text
        item["provider"] = label
        self.panel.set_translation(item_id, text, label)

    def _on_trans_failed(self, job_id: int, item_id: int, ver: int, error: str) -> None:
        item = self._cards.get(item_id)
        if item is None or item["ver"] != ver or item["status"] != "pending":
            return
        item["status"] = "failed"
        item["error"] = error
        self.panel.set_failed(item_id, error)
        now = time.time()
        if now - self._last_error_toast > 6:
            self._last_error_toast = now
            short = error if len(error) <= 60 else error[:58] + "…"
            self.panel.toast_show(f"翻译失败：{short}（点击卡片可重试）", 2800)

    def retry_item(self, item_id: int) -> None:
        item = self._cards.get(item_id)
        if item is None or item["status"] == "pending":
            return
        item["ver"] += 1
        item["status"] = "pending"
        item["error"] = ""
        item["translation"] = ""
        self.panel.set_pending(item_id)
        self._enqueue(item)

    def clear_all(self) -> None:
        had = bool(self._cards)
        self.tracker.reset()
        self._cards.clear()
        self.panel.clear_cards()
        self._update_detail()
        if had:
            self.panel.toast_show("已清空台词记录")

    # ------------------------------------------------------------------ 面板动作
    def _on_direction_changed(self, direction: str) -> None:
        if direction not in DIRECTIONS or direction == self.cfg.direction:
            return
        self.cfg.direction = direction
        save_config(self.cfg)
        zh, en = DIRECTIONS[direction]
        self.panel.toast_show(f"翻译方向：{zh} → {en}" if direction != "auto" else "翻译方向：自动检测")

    def _on_pin_changed(self, checked: bool) -> None:
        self.cfg.panel_on_top = bool(checked)
        save_config(self.cfg)

    def _on_lock_changed(self, locked: bool) -> None:
        self.cfg.overlay_locked = bool(locked)
        save_config(self.cfg)
        self.panel.toast_show("选区框已锁定，不能再拖动/缩放" if locked else "选区框已解锁")

    def _on_rect_committed(self, rect: tuple) -> None:
        self.cfg.overlay_rect = [int(v) for v in rect]
        save_config(self.cfg)

    # ------------------------------------------------------------------ 设置
    def open_settings(self) -> None:
        dlg = SettingsDialog(self.cfg, self.panel)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_cfg = dlg.result_config()
        # 保留非设置对话框里的运行时字段
        new_cfg.overlay_rect = self.cfg.overlay_rect
        new_cfg.overlay_locked = self.cfg.overlay_locked
        new_cfg.panel_geometry = self.cfg.panel_geometry
        new_cfg.min_score = self.cfg.min_score
        self.cfg = new_cfg
        save_config(self.cfg)

        self._timer.setInterval(self.cfg.interval_ms)
        self.tracker.configure(self.cfg.stable_ms, self.cfg.disappear_ms)
        self.ocr_worker.set_min_score(self.cfg.min_score)
        self.panel.set_font_size(self.cfg.font_size)
        self.panel.set_engine_chip(self.cfg.engine)
        self.panel.set_pinned(self.cfg.panel_on_top)
        if len(self._cards) > self.cfg.max_cards:
            for rid in self.panel.trim_cards(self.cfg.max_cards):
                self._cards.pop(rid, None)
        self._update_detail()
        self.panel.toast_show("设置已保存")

    # ------------------------------------------------------------------ 复制 / 导出
    def copy_all(self) -> None:
        cards = self.panel.card_texts()
        if not cards:
            self.panel.toast_show("还没有可复制的台词")
            return
        QGuiApplication.clipboard().setText(cards_to_clipboard(cards))
        self.panel.toast_show(f"已复制全部台词（{len(cards)} 条）")

    def export_history(self) -> None:
        cards = self.panel.card_texts()
        if not cards:
            self.panel.toast_show("还没有可导出的台词")
            return
        now = time.localtime()
        desktop = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DesktopLocation
        ) or str(Path.home())
        default_path = str(Path(desktop) / default_export_name(now))
        path, _ = QFileDialog.getSaveFileName(
            self.panel,
            "导出台词记录",
            default_path,
            "文本文件 (*.txt);;所有文件 (*.*)",
        )
        if not path:
            return
        content = cards_to_export(
            cards,
            ENGINES.get(self.cfg.engine, self.cfg.engine),
            self.cfg.direction,
            now,
        )
        try:
            # utf-8-sig 让 Windows 记事本直接正确显示中文
            Path(path).write_text(content, encoding="utf-8-sig")
        except OSError as exc:
            self.panel.toast_show(f"导出失败：{exc}")
            return
        self.panel.toast_show(f"已导出 {len(cards)} 条到 {Path(path).name}", 2600)

    # ------------------------------------------------------------------ 退出
    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        self._timer.stop()
        self._running = False
        try:
            self.cfg.overlay_rect = [int(v) for v in self.overlay.sel_rect().getRect()]
            self.cfg.panel_geometry = self.panel.geometry_list()
            save_config(self.cfg)
        except Exception:
            pass
        try:
            self.overlay.hide()
            self.panel.hide()
        except Exception:
            pass
        try:
            self.ocr_worker.stop()
            self.trans_worker.stop()
            self.ocr_worker.wait(2000)
            if self.ocr_worker.isRunning():
                self.ocr_worker.terminate()
                self.ocr_worker.wait(500)
            self.trans_worker.wait(2500)
            if self.trans_worker.isRunning():
                self.trans_worker.terminate()
                self.trans_worker.wait(500)
        except Exception:
            pass
        self.app.quit()
