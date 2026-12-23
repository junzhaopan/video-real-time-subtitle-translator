"""离屏 UI 自动化测试：不干扰桌面上的真实使用，验证面板 / 设置 / 选区框交互逻辑。"""
from __future__ import annotations

import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# 该测试文件位于 .tmp_test/ 下，项目根目录是上一级
if not os.path.isdir(os.path.join(ROOT, "core")):
    ROOT = os.path.dirname(ROOT)
    sys.path.insert(0, ROOT)

from PySide6.QtCore import QEvent, QPointF, QRect, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from core.config import AppConfig  # noqa: E402
from ui import theme  # noqa: E402
from ui.overlay import SelectionOverlay  # noqa: E402
from ui.panel import TranslationPanel  # noqa: E402
from ui.settings_dialog import SettingsDialog  # noqa: E402

app.setStyle("Fusion")
app.setStyleSheet(theme.app_qss())

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {detail}")


def pump(ms=80):
    end = time.time() + ms / 1000.0
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()


def send_mouse(widget, etype, local, global_pt, button, buttons):
    ev = QMouseEvent(etype, QPointF(local), QPointF(global_pt), button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, ev)


def test_panel():
    print("== 主面板 ==")
    cfg = AppConfig(panel_on_top=True)
    panel = TranslationPanel(cfg)
    panel.restore_geometry(None)
    panel.show()
    pump()
    got = {"toggle": 0, "clear": 0, "export": 0, "copy_all": 0, "settings": 0, "dir": [], "retry": [], "copied": []}
    panel.toggleRequested.connect(lambda: got.__setitem__("toggle", got["toggle"] + 1))
    panel.clearRequested.connect(lambda: got.__setitem__("clear", got["clear"] + 1))
    panel.exportRequested.connect(lambda: got.__setitem__("export", got["export"] + 1))
    panel.copyAllRequested.connect(lambda: got.__setitem__("copy_all", got["copy_all"] + 1))
    panel.settingsRequested.connect(lambda: got.__setitem__("settings", got["settings"] + 1))
    panel.directionChanged.connect(lambda d: got["dir"].append(d))
    panel.retryRequested.connect(lambda i: got["retry"].append(i))
    panel.cardCopied.connect(lambda i: got["copied"].append(i))

    panel.primary_btn.click()
    panel.clear_btn.click()
    panel.export_btn.click()
    panel.copy_all_btn.click()
    panel.engine_chip.click()
    pump(30)
    check("按钮信号：开始/清空/导出/复制全部/设置",
          got["toggle"] == 1 and got["clear"] == 1 and got["export"] == 1 and got["copy_all"] == 1 and got["settings"] == 1,
          str(got))

    panel.seg._buttons["en2zh"].click()
    panel.seg._buttons["auto"].click()
    panel.seg._buttons["zh2en"].click()
    pump(30)
    check("方向分段控件", got["dir"] == ["en2zh", "auto", "zh2en"], str(got["dir"]))

    check("初始空状态可见且计数 0", panel.empty_state.isVisible() and panel.count_chip.text() == "0 条")
    check("初始按钮文案", panel.primary_btn.text().strip() == "开始监听")
    panel.set_running(True)
    pump(20)
    check("运行中文案与属性", panel.primary_btn.text().strip() == "暂停监听" and panel.primary_btn.property("running") == "true")
    panel.set_state("running")
    panel.set_pinned(False)
    pump(30)
    check("置顶开关生效", not (panel.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
    panel.set_pinned(True)
    pump(30)
    check("重新置顶生效", bool(panel.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
    panel.set_running(False)

    t0 = time.time()
    panel.add_card({"id": 1, "original": "今天我们来聊聊人工智能的未来。", "ts": t0})
    panel.add_card({"id": 2, "original": "别担心，一切都会好起来的。", "ts": t0})
    panel.add_card({"id": 3, "original": "这个价格太贵了，能便宜一点吗？", "ts": t0})
    pump(300)
    check("添加 3 张卡片", panel.count_chip.text() == "3 条" and not panel.empty_state.isVisible())
    c1 = panel._cards[1]
    check("新卡片为翻译中", c1.status == "pending" and c1.trans_label.text() == "翻译中…" and c1.trans_label.property("state") == "pending")

    panel.set_translation(1, "Let's talk about the future of artificial intelligence today.", "本地离线模型")
    pump(50)
    check("译文写入与提供方标签", c1.status == "done" and "artificial intelligence" in c1.trans_label.text()
          and c1.provider_tag.isVisible() and c1.provider_tag.text() == "本地离线模型" and c1.copy_btn.isVisible())
    check("复制按钮初始隐藏状态切换", panel._cards[2].copy_btn.isHidden() and panel._cards[2].provider_tag.isHidden())

    c1.copy_btn.click()
    pump(30)
    clip = QGuiApplication.clipboard().text()
    check("单卡复制（原文+译文）", clip == "今天我们来聊聊人工智能的未来。\nLet's talk about the future of artificial intelligence today.", clip)
    check("单卡复制信号", got["copied"] == [1])

    panel.update_original(2, "别担心，一切都会好起来的，真的。")
    panel.set_pending(2)
    pump(30)
    check("原文更新", panel._cards[2].original_label.text() == "别担心，一切都会好起来的，真的。")

    panel.set_failed(2, "本地翻译模型缺失：models/opus-mt-en-zh")
    pump(30)
    c2 = panel._cards[2]
    check("失败态样式与文案", c2.status == "failed" and "点击重试" in c2.trans_label.text()
          and "本地翻译模型缺失" in c2.trans_label.text() and c2.trans_label.property("state") == "failed")
    c2.trans_label.clicked.emit()
    pump(30)
    check("点击重试触发信号", got["retry"] == [2])

    panel.set_translation(3, "It's too expensive. Can you make it cheaper?", "本地离线模型")
    panel.set_font_size(20)
    pump(30)
    check("字号动态更新", panel._cards[3].trans_label.font().pixelSize() == 20 and panel._cards[2].trans_label.font().pixelSize() == 20)
    panel.set_font_size(16)
    pump(30)

    texts = panel.card_texts()
    check("card_texts 顺序与字段", [t["original"][:2] for t in texts] == ["今天", "别担", "这个"]
          and texts[2]["status"] == "done" and texts[1]["status"] == "failed" and texts[0]["index"] == 1)

    removed = panel.trim_cards(2)
    pump(30)
    check("超出上限裁剪最早卡片", removed == [1] and panel.count_chip.text() == "2 条" and 1 not in panel._cards)
    check("裁剪后重新编号", panel._cards[2].index_chip.text() == "#01" and panel._cards[3].index_chip.text() == "#02")

    # 自动滚动：加很多卡片
    for i in range(4, 16):
        panel.add_card({"id": i, "original": f"第 {i} 句字幕内容，用来测试自动滚动。", "ts": t0})
        panel.set_translation(i, f"Subtitle line {i}.", "本地离线模型")
    pump(500)
    sb = panel.scroll.verticalScrollBar()
    check("新卡片自动滚动到底部", sb.maximum() > 0 and sb.value() == sb.maximum(), f"{sb.value()}/{sb.maximum()} auto={panel._auto_scroll}")
    sb.setValue(0)
    pump(60)
    check("向上翻看后暂停自动跟随", not panel._auto_scroll and "已向上翻看" in panel.list_hint.text(), panel.list_hint.text())
    panel.add_card({"id": 16, "original": "新来的一句。", "ts": t0})
    pump(150)
    check("翻看时新卡片不强制滚动", sb.value() < 60, str(sb.value()))
    sb.setValue(sb.maximum())
    pump(60)
    check("滚回底部恢复跟随", panel._auto_scroll)
    panel.add_card({"id": 17, "original": "又来一句。", "ts": t0})
    pump(200)
    check("恢复跟随后继续自动到底", sb.value() == sb.maximum(), f"{sb.value()}/{sb.maximum()}")

    panel.copy_all_btn.click()
    # 等一帧后读取剪贴板（copy_all 由控制器实现，这里只测面板信号已发过）

    panel.toast_show("第一条提示")
    pump(60)
    panel.toast_show("第二条提示，替换上一条", 260)
    pump(60)
    check("轻提示可连续显示", panel.toast.isVisible() and panel.toast.text() == "第二条提示，替换上一条")
    pump(700)
    check("轻提示自动淡出隐藏", not panel.toast.isVisible())

    panel.clear_cards()
    pump(60)
    check("清空后回到空状态", panel.count_chip.text() == "0 条" and panel.empty_state.isVisible() and panel._cards == {})
    panel.close()


def test_settings():
    print("== 设置对话框 ==")
    cfg = AppConfig(engine="local", interval_ms=180, stable_ms=320, disappear_ms=1200, font_size=16, max_cards=300, panel_on_top=True)
    dlg = SettingsDialog(cfg)
    dlg.show()
    pump(60)
    check("初始引擎选中本地", dlg._engine() == "local" and dlg.stack.currentIndex() == 0)
    check("4 个引擎页", dlg.stack.count() == 4)
    check("初始参数读取", dlg.interval_stepper.value() == 180 and dlg.stable_stepper.value() == 320
          and dlg.disappear_stepper.value() == 1200 and dlg.font_stepper.value() == 16 and dlg.cards_stepper.value() == 300)

    dlg._engine_buttons["online"].click()
    pump(30)
    check("切换在线引擎页", dlg._engine() == "online" and dlg.stack.currentIndex() == 1)
    check("在线引擎无需 Key 可保存", dlg.result_config().engine == "online")

    dlg._engine_buttons["deepl"].click()
    pump(30)
    dlg.save_btn.click()
    pump(30)
    check("DeepL 空 Key 被拦截", dlg.error_label.isVisible() and dlg.result() == 0)
    dlg.deepl_key.setText("test-key:fx")
    dlg.save_btn.click()
    pump(30)
    check("DeepL 填 Key 后保存通过", dlg.result() == 1 and dlg.result_config().engine == "deepl"
          and dlg.result_config().deepl_key == "test-key:fx")
    dlg.done(0)
    pump(30)

    dlg2 = SettingsDialog(cfg)
    dlg2.show()
    pump(40)
    dlg2._engine_buttons["openai"].click()
    pump(30)
    dlg2.save_btn.click()
    pump(30)
    check("OpenAI 空 Key 被拦截", dlg2.error_label.isVisible() and dlg2.result() == 0)
    dlg2.openai_key.setText("sk-test")
    dlg2.openai_base.setText("https://api.deepseek.com/v1")
    dlg2.openai_model.setText("deepseek-chat")
    dlg2.save_btn.click()
    pump(30)
    rcfg = dlg2.result_config()
    check("OpenAI 填完整后保存通过", dlg2.result() == 1 and rcfg.engine == "openai" and rcfg.openai_key == "sk-test"
          and rcfg.openai_model == "deepseek-chat" and rcfg.openai_base == "https://api.deepseek.com/v1")
    dlg2.done(0)
    pump(30)

    dlg3 = SettingsDialog(cfg)
    dlg3.show()
    pump(40)
    dlg3.interval_stepper.plus_btn.click()
    dlg3.interval_stepper.plus_btn.click()
    dlg3.stable_stepper.minus_btn.click()
    dlg3.disappear_stepper.plus_btn.click()
    dlg3.font_stepper.plus_btn.click()
    dlg3.font_stepper.plus_btn.click()
    dlg3.cards_stepper.plus_btn.click()
    dlg3.pin_switch.click()
    dlg3._engine_buttons["online"].click()
    pump(30)
    c = dlg3.result_config()
    check("步进器与开关", c.interval_ms == 220 and c.stable_ms == 270 and c.disappear_ms == 1300
          and c.font_size == 18 and c.max_cards == 350 and c.panel_on_top is False and c.engine == "online",
          f"{c.interval_ms},{c.stable_ms},{c.disappear_ms},{c.font_size},{c.max_cards},{c.panel_on_top},{c.engine}")
    dlg3.deepl_key.setText("keepme")
    dlg3._reset_defaults()
    pump(30)
    c2 = dlg3.result_config()
    check("恢复默认保留 Key", c2.engine == "local" and c2.interval_ms == 180 and c2.font_size == 16
          and c2.panel_on_top is True and c2.deepl_key == "keepme")
    dlg3.cancel_btn.click()
    pump(30)
    check("取消关闭", dlg3.result() == 0)
    dlg3.close()
    dlg.cancel_btn.click()
    pump(30)


def test_overlay():
    print("== 选区框 ==")
    screen = QGuiApplication.primaryScreen().geometry()
    W, H = screen.width(), screen.height()
    ov = SelectionOverlay(QRect(100, min(220, H - 160), 420, 80))
    ov.show()
    pump(80)
    check("初始位置不变", ov.sel_rect() == QRect(100, min(220, H - 160), 420, 80), str(ov.sel_rect()))
    check("工具栏在选区上方", not ov._below and ov._tb_rect.bottom() < ov._sel_local.top(), f"below={ov._below}")
    check("窗口掩码非空且比选区大", not ov.mask().isEmpty() and ov.width() > 420 and ov.height() > 80)

    got = {"toggle": 0, "clear": 0, "close": 0, "lock": [], "rect": []}
    ov.toggleRequested.connect(lambda: got.__setitem__("toggle", got["toggle"] + 1))
    ov.clearRequested.connect(lambda: got.__setitem__("clear", got["clear"] + 1))
    ov.closeRequested.connect(lambda: got.__setitem__("close", got["close"] + 1))
    ov.lockChanged.connect(lambda b: got["lock"].append(b))
    ov.rectCommitted.connect(lambda r: got["rect"].append(r))

    ov.toolbar.primary.click()
    ov.toolbar.clear_btn.click()
    ov.toolbar.close_btn.click()
    pump(20)
    check("工具栏按钮信号", got["toggle"] == 1 and got["clear"] == 1 and got["close"] == 1, str(got))

    sel_before_hide = ov.sel_rect()
    check("初始选区框可见", ov.isVisible())
    ov.set_state("running")
    pump(30)
    check("运行态文案与色调", "监听中" in ov.toolbar.status.text() and ov.toolbar.primary.text() == "暂停"
          and ov.toolbar.primary.property("tone") == "running", ov.toolbar.status.text())
    check("监听中选区框隐身且选区不变", not ov.isVisible() and ov.sel_rect() == sel_before_hide)
    ov.set_state("paused")
    pump(30)
    check("暂停态文案与色调", ov.toolbar.primary.text() == "继续" and ov.toolbar.primary.property("tone") == "paused"
          and ("已暂停" in ov.toolbar.status.text()))
    check("暂停后选区框重新显示", ov.isVisible())
    ov.set_state("error")
    pump(30)
    check("异常态也显示选区框", ov.isVisible() and "异常" in ov.toolbar.status.text())
    ov.set_state("idle")
    pump(30)
    check("待机态文案与可见", ov.toolbar.primary.text() == "开始" and ov.toolbar.primary.property("tone") == "idle"
          and ov.isVisible())

    # --- 拖动选区右下角手柄缩放 ---
    start = ov.sel_rect()
    se_center_local = ov._ring_rect.bottomRight() - __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(6, 6)
    g0 = ov.mapToGlobal(se_center_local)
    send_mouse(ov, QEvent.Type.MouseButtonPress, se_center_local, g0, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    g1 = g0 + __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(40, 20)
    send_mouse(ov, QEvent.Type.MouseMove, se_center_local + g1 - g0, g1, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    send_mouse(ov, QEvent.Type.MouseButtonRelease, se_center_local + g1 - g0, g1, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    pump(60)
    new = ov.sel_rect()
    check("SE 手柄放大选区", new.width() == start.width() + 40 and new.height() == start.height() + 20
          and new.topLeft() == start.topLeft(), f"{start} -> {new}")
    check("拖动结束发出 rectCommitted", got["rect"] and got["rect"][-1] == (new.x(), new.y(), new.width(), new.height()), str(got["rect"]))

    # --- 最小尺寸限制（拖 NW 手柄向右下过度）---
    QPoint = __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint
    before = ov.sel_rect()
    nw_center_local = ov._ring_rect.topLeft() + QPoint(6, 6)
    g0 = ov.mapToGlobal(nw_center_local)
    send_mouse(ov, QEvent.Type.MouseButtonPress, nw_center_local, g0, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    g1 = g0 + QPoint(2000, 2000)
    send_mouse(ov, QEvent.Type.MouseMove, nw_center_local + g1 - g0, g1, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    send_mouse(ov, QEvent.Type.MouseButtonRelease, nw_center_local + g1 - g0, g1, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    pump(60)
    after = ov.sel_rect()
    check("缩放不小于最小尺寸", after.width() >= 140 and after.height() >= 36 and after.bottomRight() == before.bottomRight(),
          f"{before} -> {after}")

    # --- 通过工具栏拖动整体移动 ---
    before = ov.sel_rect()
    grip_local = ov.toolbar.geometry().topLeft() + QPoint(14, 18)
    grip_global = ov.toolbar.mapToGlobal(grip_local)
    send_mouse(ov.toolbar, QEvent.Type.MouseButtonPress, grip_local, grip_global, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    g1 = grip_global + QPoint(-30, -80)
    send_mouse(ov.toolbar, QEvent.Type.MouseMove, grip_local + (g1 - grip_global), g1, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    send_mouse(ov.toolbar, QEvent.Type.MouseButtonRelease, grip_local + (g1 - grip_global), g1, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    pump(60)
    moved = ov.sel_rect()
    check("拖动工具栏握把移动选区", moved.topLeft() == before.topLeft() + QPoint(-30, -80) and moved.size() == before.size(),
          f"{before} -> {moved}")

    # --- 锁定位置后不能拖动/缩放 ---
    ov.toolbar.lock_btn.click()
    pump(30)
    check("锁定按钮状态与信号", ov.is_locked() and got["lock"] == [True] and ov.toolbar.lock_btn.text() == "已锁定")
    locked_before = ov.sel_rect()
    g0 = ov.mapToGlobal(QPoint(30, 30) + QPoint(ov._ring_rect.left(), ov._ring_rect.top()))
    # 直接对选区的 SE 手柄位置发拖动
    se_local = ov._ring_rect.bottomRight() - QPoint(6, 6)
    g0 = ov.mapToGlobal(se_local)
    send_mouse(ov, QEvent.Type.MouseButtonPress, se_local, g0, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    g1 = g0 + QPoint(30, 30)
    send_mouse(ov, QEvent.Type.MouseMove, se_local + g1 - g0, g1, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    send_mouse(ov, QEvent.Type.MouseButtonRelease, se_local + g1 - g0, g1, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    pump(40)
    check("锁定后拖动无效", ov.sel_rect() == locked_before)
    ov.toolbar.lock_btn.click()
    pump(30)
    check("解锁", not ov.is_locked() and got["lock"] == [True, False])

    # --- 靠近顶部时工具栏自动翻到下方 ---
    ov2 = SelectionOverlay(QRect(120, 6, 460, 70))
    ov2.show()
    pump(80)
    check("顶部选区：工具栏翻到下方", ov2._below and ov2._tb_rect.top() > ov2._sel_local.bottom(),
          f"below={ov2._below} tb={ov2._tb_rect} sel={ov2._sel_local}")
    check("翻转后窗口不超出屏幕顶部", ov2.geometry().top() >= 0 and ov2.geometry().bottom() <= H, str(ov2.geometry()))
    check("翻转后掩码包含工具栏区域", ov2.mask().contains(ov2._tb_rect.center()) and not ov2.mask().contains(ov2._sel_local.center()))
    ov2.close()
    ov.close()


if __name__ == "__main__":
    test_panel()
    test_settings()
    test_overlay()
    print(f"\nUI 测试通过 {PASS} 项，失败 {FAIL} 项")
    sys.exit(1 if FAIL else 0)
