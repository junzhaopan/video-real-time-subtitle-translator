"""截图工具风格的选区框（Overlay）。

- 无边框、置顶、不占任务栏、鼠标不激活窗口；
- 边框/手柄/工具栏都画在选区**外侧**，选区内部没有窗口区域（鼠标穿透、也不会被抓进画面）；
- 拖动手柄 8 向缩放，拖动外框或工具栏的握把移动位置；可锁定位置；
- 工具栏：开始/暂停、清空、锁定、退出，实时显示监听状态与已监听时长。
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPainterPath,
    QPen,
    QRegion,
)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from . import theme
from .widgets import repolish

MARGIN = 14          # 选区外侧的边框环宽度
TB_W = 460           # 工具栏宽度
TB_H = 38            # 工具栏高度
TB_PAD_TOP = 4       # 工具栏距窗口顶部
TB_GAP = 8           # 工具栏与边框环之间的空隙
MIN_W = 140
MIN_H = 36
EDGE_INSET = MARGIN + 4   # 选区距屏幕边缘至少留这么多，保证外侧边框环完整可见

_CURSORS = {
    "n": Qt.CursorShape.SizeVerCursor,
    "s": Qt.CursorShape.SizeVerCursor,
    "e": Qt.CursorShape.SizeHorCursor,
    "w": Qt.CursorShape.SizeHorCursor,
    "nw": Qt.CursorShape.SizeFDiagCursor,
    "se": Qt.CursorShape.SizeFDiagCursor,
    "ne": Qt.CursorShape.SizeBDiagCursor,
    "sw": Qt.CursorShape.SizeBDiagCursor,
    "move": Qt.CursorShape.SizeAllCursor,
}


def _rounded_region(rect: QRect, radius: float) -> QRegion:
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect), radius, radius)
    return QRegion(path.toFillPolygon().toPolygon())


class _Grip(QWidget):
    """工具栏左侧的拖动握把（纯装饰，鼠标事件透传给工具栏）。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(16, 24)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._color = QColor("#6B7E9F")

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        for col in (5.0, 10.0):
            for row in (6.0, 12.0, 18.0):
                p.drawEllipse(QPointF(col, row), 1.5, 1.5)
        p.end()


class _StatusDot(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._color = theme.STATE_COLORS["idle"]
        self._pulse = 0.0

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def set_pulse(self, value: float) -> None:
        self._pulse = value
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        c = QColor(self._color)
        halo = QColor(c)
        halo.setAlpha(int(40 + 60 * self._pulse))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QRectF(0, 0, 10, 10))
        p.setBrush(c)
        p.drawEllipse(QRectF(2.3, 2.3, 5.4, 5.4))
        p.end()


class OverlayToolbar(QWidget):
    toggleClicked = Signal()
    clearClicked = Signal()
    closeClicked = Signal()
    lockToggled = Signal(bool)
    dragBegin = Signal(QPoint)
    dragMove = Signal(QPoint)
    dragEnd = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("OverlayToolbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(TB_W, TB_H)
        self._pressing = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 0, 8, 0)
        lay.setSpacing(6)

        self.grip = _Grip(self)
        self.dot = _StatusDot(self)
        self.status = QLabel("已暂停 · 对准字幕后点「开始」")
        self.status.setObjectName("OvStatus")
        self.status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.status.setMinimumWidth(150)
        self.status.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        self.lock_btn = QPushButton("锁定位置")
        self.lock_btn.setObjectName("OvGhost")
        self.lock_btn.setCheckable(True)
        self.lock_btn.setFixedHeight(26)
        self.lock_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lock_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lock_btn.setToolTip("锁定后选区框不能再拖动或缩放")

        self.primary = QPushButton("开始")
        self.primary.setObjectName("OvPrimary")
        self.primary.setFixedHeight(26)
        self.primary.setMinimumWidth(64)
        self.primary.setCursor(Qt.CursorShape.PointingHandCursor)
        self.primary.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.clear_btn = QPushButton("清空")
        self.clear_btn.setObjectName("OvGhost")
        self.clear_btn.setFixedHeight(26)
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clear_btn.setToolTip("清空主面板里已记录的台词")

        self.close_btn = QPushButton("退出")
        self.close_btn.setObjectName("OvGhost")
        self.close_btn.setFixedHeight(26)
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.close_btn.setToolTip("关闭选区框并退出程序")

        lay.addWidget(self.grip)
        lay.addWidget(self.dot)
        lay.addWidget(self.status, 1)
        lay.addWidget(self.primary)
        lay.addWidget(self.clear_btn)
        lay.addWidget(self.close_btn)
        lay.addWidget(self.lock_btn)

        self.primary.clicked.connect(self.toggleClicked)
        self.clear_btn.clicked.connect(self.clearClicked)
        self.close_btn.clicked.connect(self.closeClicked)
        self.lock_btn.toggled.connect(self.lockToggled)

    # ---- 状态展示 ----
    def set_status(self, text: str, color: QColor, tone: str) -> None:
        if self.status.text() != text:
            self.status.setText(text)
        if self.dot._color != color:
            self.dot.set_color(color)
        if self.primary.property("tone") != tone:
            self.primary.setProperty("tone", tone)
            repolish(self.primary)

    def set_primary_text(self, text: str) -> None:
        if self.primary.text() != text:
            self.primary.setText(text)
            self.primary.setFixedWidth(max(64, QFontMetrics(self.primary.font()).horizontalAdvance(text) + 26))

    def set_locked(self, locked: bool) -> None:
        self.lock_btn.blockSignals(True)
        self.lock_btn.setChecked(locked)
        self.lock_btn.blockSignals(False)
        self.lock_btn.setText("已锁定" if locked else "锁定位置")
        self.grip.set_color("#4A5875" if locked else "#6B7E9F")

    # ---- 拖动工具栏（按钮区域除外）----
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressing = True
            self.dragBegin.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._pressing and event.buttons() & Qt.MouseButton.LeftButton:
            self.dragMove.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._pressing:
            self._pressing = False
            self.dragEnd.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class SelectionOverlay(QWidget):
    toggleRequested = Signal()
    clearRequested = Signal()
    closeRequested = Signal()
    lockChanged = Signal(bool)
    rectCommitted = Signal(tuple)  # (x, y, w, h) 全局逻辑坐标

    def __init__(self, rect: QRect, locked: bool = False) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setWindowTitle("字幕同传 · 选区框")

        self._sel = QRect(rect)
        self._sel.setWidth(max(MIN_W, self._sel.width()))
        self._sel.setHeight(max(MIN_H, self._sel.height()))
        self._locked = bool(locked)
        self._state = "idle"
        self._hover_zone: str | None = None
        self._drag: dict | None = None
        self._below = False
        self._flip_override: bool | None = None
        self._accum = 0.0
        self._run_since: float | None = None
        self._sel_local = QRect()
        self._ring_rect = QRect()
        self._tb_rect = QRect()

        self.toolbar = OverlayToolbar(self)
        self.toolbar.toggleClicked.connect(self.toggleRequested)
        self.toolbar.clearClicked.connect(self.clearRequested)
        self.toolbar.closeClicked.connect(self.closeRequested)
        self.toolbar.lockToggled.connect(self._on_lock_toggled)
        self.toolbar.dragBegin.connect(self._toolbar_drag_begin)
        self.toolbar.dragMove.connect(self._toolbar_drag_move)
        self.toolbar.dragEnd.connect(self._toolbar_drag_end)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(90)
        self._pulse_timer.timeout.connect(self._on_pulse)

        self._apply_locked()
        self.clamp_into_any_screen()
        self._refresh_status()

    # ------------------------------------------------------------------ 几何
    def sel_rect(self) -> QRect:
        """当前选区（全局逻辑坐标）。"""
        return QRect(self._sel)

    def _relayout(self) -> None:
        w, h = self._sel.width(), self._sel.height()
        content_w = max(w + 2 * MARGIN, TB_W + 2 * 4)
        tb_x = (content_w - TB_W) // 2

        # 工具栏默认在选区上方；靠近屏幕顶部放不下时自动翻到选区下方
        screen = QGuiApplication.screenAt(self._sel.center()) or QGuiApplication.primaryScreen()
        if self._flip_override is not None:
            below = self._flip_override
        elif screen is not None:
            sg = screen.geometry()
            top_room = self._sel.top() - sg.top()
            bottom_room = sg.bottom() - self._sel.bottom()
            above_needed = TB_PAD_TOP + TB_H + TB_GAP + MARGIN
            below_needed = MARGIN + TB_GAP + TB_H + TB_PAD_TOP
            if top_room >= above_needed:
                below = False
            elif bottom_room >= below_needed:
                below = True
            else:
                below = bottom_room > top_room
        else:
            below = False
        self._below = below

        sel_x = (content_w - w) // 2
        if below:
            ring_top = TB_PAD_TOP
            sel_local = QRect(sel_x, ring_top + MARGIN, w, h)
            ring_rect = sel_local.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)
            tb_rect = QRect(tb_x, ring_rect.bottom() + 1 + TB_GAP, TB_W, TB_H)
            content_h = tb_rect.bottom() + 1 + TB_PAD_TOP
        else:
            tb_rect = QRect(tb_x, TB_PAD_TOP, TB_W, TB_H)
            sel_local = QRect(sel_x, TB_PAD_TOP + TB_H + TB_GAP + MARGIN, w, h)
            ring_rect = sel_local.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)
            content_h = ring_rect.bottom() + 1

        win_pos = self._sel.topLeft() - QPoint(sel_local.x(), sel_local.y())
        self._sel_local = sel_local
        self._ring_rect = ring_rect
        self._tb_rect = tb_rect
        self.setGeometry(win_pos.x(), win_pos.y(), content_w, content_h)
        self.toolbar.setGeometry(tb_rect)

        ring = QRegion(QRect(ring_rect)).subtracted(QRegion(QRect(sel_local)))
        tb_region = _rounded_region(tb_rect, 12)
        self.setMask(ring.united(tb_region))
        self.update()

    def _clamp_to_screen(self, rect: QRect) -> QRect:
        screen = QGuiApplication.screenAt(rect.center()) or QGuiApplication.primaryScreen()
        if screen is None:
            return rect
        raw = screen.geometry()
        bounds = raw.adjusted(EDGE_INSET, EDGE_INSET, -EDGE_INSET, -EDGE_INSET)
        if bounds.width() < MIN_W or bounds.height() < MIN_H:
            bounds = raw
        r = QRect(rect)
        if r.width() > bounds.width():
            r.setWidth(bounds.width())
        if r.height() > bounds.height():
            r.setHeight(bounds.height())
        if r.left() < bounds.left():
            r.moveLeft(bounds.left())
        if r.top() < bounds.top():
            r.moveTop(bounds.top())
        if r.right() > bounds.right():
            r.moveRight(bounds.right())
        if r.bottom() > bounds.bottom():
            r.moveBottom(bounds.bottom())
        return r

    def clamp_into_any_screen(self) -> None:
        r = self._sel
        target = None
        for screen in QGuiApplication.screens():
            inner = screen.geometry().adjusted(EDGE_INSET, EDGE_INSET, -EDGE_INSET, -EDGE_INSET)
            inter = inner.intersected(r)
            if inter.width() >= min(80, r.width()) and inter.height() >= min(24, r.height()):
                target = inner
                break
        if target is None:
            screen = QGuiApplication.primaryScreen()
            raw = screen.geometry() if screen else QRect(0, 0, 1920, 1080)
            target = raw.adjusted(EDGE_INSET, EDGE_INSET, -EDGE_INSET, -EDGE_INSET)
            if target.width() < MIN_W or target.height() < MIN_H:
                target = raw
        w = max(MIN_W, min(r.width(), target.width()))
        h = max(MIN_H, min(r.height(), target.height()))
        x = max(target.left(), min(r.x(), target.right() - w + 1))
        y = max(target.top(), min(r.y(), target.bottom() - h + 1))
        self._sel = QRect(x, y, w, h)
        self._relayout()

    # ------------------------------------------------------------------ 状态
    def state(self) -> str:
        return self._state

    def set_state(self, state: str) -> None:
        if state not in ("idle", "running", "paused", "error"):
            state = "idle"
        if state == self._state:
            self._apply_visibility()
            return
        now = time.monotonic()
        if self._state == "running" and self._run_since is not None:
            self._accum += now - self._run_since
            self._run_since = None
        self._state = state
        if state == "running":
            self._run_since = now
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
        self._apply_visibility()
        self._refresh_status()
        self.update()

    def _apply_visibility(self) -> None:
        """监听中整个选区框隐身（不挡画面）；待机 / 暂停 / 异常时显示，便于对准和调整位置。"""
        if self._state == "running":
            if self.isVisible():
                self.hide()
        elif not self.isVisible():
            self.show()
            self.raise_()

    def _fmt_time(self, seconds: float) -> str:
        s = int(max(0, seconds))
        return f"{s // 60:02d}:{s % 60:02d}"

    def _refresh_status(self) -> None:
        tone_map = {"idle": "idle", "running": "running", "paused": "paused", "error": "paused"}
        color = theme.STATE_COLORS.get(self._state if self._state in theme.STATE_COLORS else "idle")
        tone = tone_map.get(self._state, "idle")
        if self._drag is not None:
            text = f"调整选区 · {self._sel.width()} × {self._sel.height()}"
            dot_color = color
        elif self._state == "running":
            elapsed = self._accum + (
                (time.monotonic() - self._run_since) if self._run_since is not None else 0.0
            )
            text = f"监听中 · {self._fmt_time(elapsed)}"
            dot_color = color
        elif self._state == "paused":
            text = (
                f"已暂停 · 已监听 {self._fmt_time(self._accum)}"
                if self._accum >= 1
                else "已暂停 · 点「继续」恢复监听"
            )
            dot_color = color
        elif self._state == "error":
            text = "识别引擎异常 · 请看主面板提示"
            dot_color = color
        else:
            text = "待机 · 对准视频字幕后点「开始」"
            dot_color = QColor("#8B9BB8")
        self.toolbar.set_status(text, dot_color, tone)
        texts = {"idle": "开始", "running": "暂停", "paused": "继续", "error": "重试"}
        self.toolbar.set_primary_text(texts.get(self._state, "开始"))

    def _on_pulse(self) -> None:
        pulse = 0.5 + 0.5 * math.sin(time.monotonic() * 4.2)
        self.toolbar.dot.set_pulse(pulse)
        self._refresh_status()
        self.update()

    # ------------------------------------------------------------------ 锁定
    def is_locked(self) -> bool:
        return self._locked

    def set_locked(self, locked: bool) -> None:
        if self._locked == locked:
            return
        self._locked = bool(locked)
        self._apply_locked()
        self.update()

    def _apply_locked(self) -> None:
        self.toolbar.set_locked(self._locked)
        if self._locked:
            self._hover_zone = None
            self.unsetCursor()
        self._refresh_status()

    def _on_lock_toggled(self, checked: bool) -> None:
        self._locked = bool(checked)
        self._apply_locked()
        self._refresh_status()
        self.update()
        self.lockChanged.emit(self._locked)

    # ------------------------------------------------------------------ 手柄/命中
    def _handle_rects(self) -> list[tuple[str, QRect]]:
        sl = self._sel_local
        rr = self._ring_rect
        cs = 12
        cx = sl.center().x()
        cy = sl.center().y()
        return [
            ("nw", QRect(rr.left() + 1, rr.top() + 1, cs, cs)),
            ("ne", QRect(rr.right() - cs, rr.top() + 1, cs, cs)),
            ("sw", QRect(rr.left() + 1, rr.bottom() - cs, cs, cs)),
            ("se", QRect(rr.right() - cs, rr.bottom() - cs, cs, cs)),
            ("n", QRect(cx - 12, rr.top() + 4, 24, 5)),
            ("s", QRect(cx - 12, rr.bottom() - 9, 24, 5)),
            ("w", QRect(rr.left() + 4, cy - 12, 5, 24)),
            ("e", QRect(rr.right() - 9, cy - 12, 5, 24)),
        ]

    def _zone_at(self, pos: QPoint) -> str | None:
        sl = self._sel_local
        rr = self._ring_rect
        for zone, rect in self._handle_rects():
            if rect.adjusted(-5, -5, 5, 5).contains(pos):
                return zone
        if rr.contains(pos) and not sl.contains(pos):
            x, y = pos.x(), pos.y()
            if sl.left() + 16 <= x <= sl.right() - 16:
                if y < sl.top():
                    return "n"
                if y > sl.bottom():
                    return "s"
            if sl.top() + 16 <= y <= sl.bottom() - 16:
                if x < sl.left():
                    return "w"
                if x > sl.right():
                    return "e"
            return "move"
        return None

    # ------------------------------------------------------------------ 鼠标
    def _begin_drag(self, zone: str, global_pos: QPoint) -> None:
        self._flip_override = self._below
        self._drag = {
            "zone": zone,
            "start_global": QPoint(global_pos),
            "start_sel": QRect(self._sel),
        }
        self._hover_zone = zone
        self._refresh_status()
        self.update()

    def _update_drag(self, global_pos: QPoint) -> None:
        d = self._drag
        if d is None:
            return
        dx = global_pos.x() - d["start_global"].x()
        dy = global_pos.y() - d["start_global"].y()
        start: QRect = d["start_sel"]
        zone: str = d["zone"]
        if zone == "move":
            new = start.translated(dx, dy)
            new = self._clamp_to_screen(new)
        else:
            left, top, right, bottom = start.left(), start.top(), start.right(), start.bottom()
            if "e" in zone:
                right = start.right() + dx
            if "w" in zone:
                left = start.left() + dx
            if "s" in zone:
                bottom = start.bottom() + dy
            if "n" in zone:
                top = start.top() + dy
            # 最小尺寸（拖动左/上边时固定对边）
            if right - left + 1 < MIN_W:
                if "w" in zone:
                    left = right - MIN_W + 1
                else:
                    right = left + MIN_W - 1
            if bottom - top + 1 < MIN_H:
                if "n" in zone:
                    top = bottom - MIN_H + 1
                else:
                    bottom = top + MIN_H - 1
            new = QRect(QPoint(left, top), QPoint(right, bottom))
            # 限制在起始选区所在屏幕内（留出外侧边框空间）
            screen = QGuiApplication.screenAt(start.center()) or QGuiApplication.primaryScreen()
            if screen is not None:
                raw_bounds = screen.geometry()
                b = raw_bounds.adjusted(EDGE_INSET, EDGE_INSET, -EDGE_INSET, -EDGE_INSET)
                if b.width() < MIN_W or b.height() < MIN_H:
                    b = raw_bounds
                if new.left() < b.left():
                    if "w" in zone:
                        new.setLeft(b.left())
                    else:
                        new.moveLeft(b.left())
                if new.top() < b.top():
                    if "n" in zone:
                        new.setTop(b.top())
                    else:
                        new.moveTop(b.top())
                if new.right() > b.right():
                    if "e" in zone:
                        new.setRight(b.right())
                    else:
                        new.moveRight(b.right())
                if new.bottom() > b.bottom():
                    if "s" in zone:
                        new.setBottom(b.bottom())
                    else:
                        new.moveBottom(b.bottom())
        self._sel = new
        self._relayout()
        self._refresh_status()

    def _end_drag(self) -> None:
        if self._drag is None:
            return
        self._drag = None
        self._flip_override = None
        self._relayout()
        self._refresh_status()
        self.update()
        self.rectCommitted.emit(self._rect_tuple())

    def _rect_tuple(self) -> tuple[int, int, int, int]:
        return (self._sel.x(), self._sel.y(), self._sel.width(), self._sel.height())

    # 工具栏拖动
    def _toolbar_drag_begin(self, global_pos: QPoint) -> None:
        if self._locked:
            return
        self._begin_drag("move", global_pos)

    def _toolbar_drag_move(self, global_pos: QPoint) -> None:
        if self._locked or self._drag is None:
            return
        self._update_drag(global_pos)

    def _toolbar_drag_end(self) -> None:
        if self._drag is not None:
            self._end_drag()

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._locked:
            return
        zone = self._zone_at(event.position().toPoint())
        if zone:
            self._begin_drag(zone, event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag is not None:
            self._update_drag(event.globalPosition().toPoint())
            event.accept()
            return
        if self._locked:
            return
        zone = self._zone_at(event.position().toPoint())
        if zone != self._hover_zone:
            self._hover_zone = zone
            if zone:
                self.setCursor(_CURSORS[zone])
            else:
                self.unsetCursor()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag is not None and event.button() == Qt.MouseButton.LeftButton:
            self._end_drag()
            event.accept()

    def leaveEvent(self, event) -> None:
        if self._drag is None and self._hover_zone is not None:
            self._hover_zone = None
            self.unsetCursor()
            self.update()
        super().leaveEvent(event)

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        sl = QRectF(self._sel_local)
        rr = QRectF(self._ring_rect)

        state_key = self._state if self._state in theme.STATE_COLORS else "idle"
        color = QColor(theme.STATE_COLORS[state_key])
        if self._state == "idle":
            color = QColor("#7C9BFF")
        running = self._state == "running"
        pulse = (0.5 + 0.5 * math.sin(time.monotonic() * 4.2)) if running else 0.0
        if self._locked:
            color = QColor("#8493AE")

        # 1) 外侧深色玻璃环（中间挖空）
        ring_path = QPainterPath()
        ring_path.setFillRule(Qt.FillRule.OddEvenFill)
        ring_path.addRoundedRect(rr.adjusted(0.5, 0.5, -0.5, -0.5), 13, 13)
        ring_path.addRect(sl)
        glass = QColor(8, 12, 21, 160) if not self._locked else QColor(8, 12, 21, 175)
        p.fillPath(ring_path, glass)

        # 2) 运行中的呼吸光晕
        if running and not self._locked:
            glow = QColor(color)
            glow.setAlpha(int(60 + 70 * pulse))
            pen = QPen(glow, 2.4)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rr.adjusted(1.2, 1.2, -1.2, -1.2), 12, 12)
            inner_glow = QColor(color)
            inner_glow.setAlpha(int(26 + 40 * pulse))
            p.setPen(QPen(inner_glow, 6.0))
            p.drawRoundedRect(sl.adjusted(-2, -2, 2, 2), 7, 7)

        # 3) 外圈细线
        outer = QColor(color)
        outer.setAlpha(140 if not self._locked else 110)
        p.setPen(QPen(outer, 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rr.adjusted(0.5, 0.5, -0.5, -0.5), 13, 13)

        # 4) 选区边框（紧贴选区内缘，不进入选区内侧像素）
        border = QColor(color)
        if self._locked:
            border.setAlpha(150)
        p.setPen(QPen(border, 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(sl.adjusted(-1.0, -1.0, 1.0, 1.0), 6, 6)

        # 5) 手柄
        fill = QColor(color)
        fill.setAlpha(235 if not self._locked else 110)
        for zone, rect in self._handle_rects():
            painter_rect = QRectF(rect)
            if self._hover_zone == zone and not self._locked and self._drag is None:
                p.setPen(QPen(QColor(255, 255, 255, 220), 1.2))
                p.setBrush(QColor(color.red(), color.green(), color.blue(), 255))
                p.drawRoundedRect(painter_rect, 3.5, 3.5)
            elif zone in ("n", "s", "w", "e"):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fill)
                p.drawRoundedRect(painter_rect, 2.5, 2.5)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fill)
                p.drawRoundedRect(painter_rect, 3.5, 3.5)
        p.end()
