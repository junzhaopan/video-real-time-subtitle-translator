"""可复用的小部件：图标按钮、状态胶囊、开关、步进器、轻提示、缩放手柄等。"""
from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from . import theme


class IconButton(QPushButton):
    """单色字形图标按钮（Segoe MDL2 Assets），支持悬停底色与选中态。"""

    def __init__(
        self,
        glyph: str,
        tooltip: str = "",
        *,
        size: int = 30,
        glyph_px: int = 13,
        color: str = theme.TEXT_SECONDARY,
        checked_color: str = theme.ACCENT,
        checkable: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setCheckable(checkable)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._glyph = glyph
        self._glyph_px = glyph_px
        self._color = QColor(color)
        self._checked_color = QColor(checked_color)
        self._hover = False
        if tooltip:
            self.setToolTip(tooltip)

    def set_glyph(self, glyph: str) -> None:
        self._glyph = glyph
        self.update()

    def set_checked_color(self, color: str) -> None:
        self._checked_color = QColor(color)
        self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.width() * 0.3
        if self.isChecked():
            bg = QColor(self._checked_color)
            bg.setAlpha(40)
            p.setPen(QPen(QColor(self._checked_color.red(), self._checked_color.green(), self._checked_color.blue(), 110), 1))
            p.setBrush(bg)
            p.drawRoundedRect(rect, radius, radius)
        elif self.isDown():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 28))
            p.drawRoundedRect(rect, radius, radius)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(rect, radius, radius)

        if not self.isEnabled():
            color = QColor(theme.TEXT_MUTED)
            color.setAlpha(110)
        elif self.isChecked():
            color = self._checked_color
        elif self._hover:
            color = QColor(theme.TEXT)
        else:
            color = self._color
        theme.draw_glyph(p, QRectF(self.rect()), self._glyph, color, self._glyph_px)
        p.end()


class StatusPill(QWidget):
    """带圆点的状态胶囊：文字 + 状态色。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._text = "已就绪"
        self._color = QColor(theme.ACCENT)
        self._font = theme.font(11, 600)
        self.setFixedHeight(26)
        self.setMinimumWidth(74)

    def set_state(self, text: str, color: str | QColor) -> None:
        self._text = text
        self._color = QColor(color) if isinstance(color, str) else color
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self._font)
        text_w = fm.horizontalAdvance(self._text)
        return QSize(10 + 8 + 6 + text_w + 12, 26)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2
        bg = QColor(self._color)
        bg.setAlpha(24)
        border = QColor(self._color)
        border.setAlpha(72)
        p.setPen(QPen(border, 1))
        p.setBrush(bg)
        p.drawRoundedRect(rect, radius, radius)
        # 状态圆点（外圈淡光晕）
        cx, cy = 14.0, rect.center().y()
        halo = QColor(self._color)
        halo.setAlpha(60)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(cx, cy), 3.2, 3.2)
        # 文字
        p.setFont(self._font)
        p.setPen(QColor("#E6EDFA"))
        text_rect = QRectF(24, 0, rect.width() - 30, rect.height())
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._text)
        p.end()


class Switch(QAbstractButton):
    """胶囊拨动开关（带滑动动画）。"""

    def __init__(self, checked: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._pos = 1.0 if checked else 0.0
        self.blockSignals(True)
        self.setChecked(checked)
        self.blockSignals(False)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.toggled.connect(self._on_toggled)

    def _on_anim(self, value) -> None:
        self._pos = float(value)
        self.update()

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2
        off = QColor("#243149")
        on_a = QColor("#4C78FF")
        on_b = QColor("#8A5CF6")
        t = self._pos
        c0 = QColor(
            int(off.red() + (on_a.red() - off.red()) * t),
            int(off.green() + (on_a.green() - off.green()) * t),
            int(off.blue() + (on_a.blue() - off.blue()) * t),
        )
        c1 = QColor(
            int(off.red() + (on_b.red() - off.red()) * t),
            int(off.green() + (on_b.green() - off.green()) * t),
            int(off.blue() + (on_b.blue() - off.blue()) * t),
        )
        grad = QLinearGradient(rect.topLeft(), rect.topRight())
        grad.setColorAt(0.0, c0)
        grad.setColorAt(1.0, c1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(rect, radius, radius)
        # 滑块
        d = rect.height() - 6
        x = rect.left() + 3 + (rect.width() - d - 6) * self._pos
        knob = QRectF(x, rect.top() + 3, d, d)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawEllipse(knob.translated(0, 1))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(knob)
        p.end()


class Stepper(QWidget):
    """[−] 数值 [+] 步进器。"""

    valueChanged = Signal(int)

    def __init__(
        self,
        value: int,
        minimum: int,
        maximum: int,
        step: int,
        unit: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._min = minimum
        self._max = maximum
        self._step = step
        self._unit = unit
        self._value = max(minimum, min(maximum, int(value)))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.minus_btn = QPushButton("−")
        self.plus_btn = QPushButton("+")
        for b in (self.minus_btn, self.plus_btn):
            b.setObjectName("StepBtn")
            b.setFixedSize(28, 28)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.minus_btn.clicked.connect(lambda: self._bump(-self._step))
        self.plus_btn.clicked.connect(lambda: self._bump(self._step))
        self.label = QLabel()
        self.label.setObjectName("StepValue")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setMinimumWidth(68)
        lay.addWidget(self.minus_btn)
        lay.addWidget(self.label)
        lay.addWidget(self.plus_btn)
        self._refresh()

    def value(self) -> int:
        return self._value

    def setValue(self, v: int, emit: bool = False) -> None:
        v = max(self._min, min(self._max, int(v)))
        if v != self._value:
            self._value = v
            self._refresh()
            if emit:
                self.valueChanged.emit(v)

    def _bump(self, delta: int) -> None:
        self.setValue(self._value + delta, emit=True)

    def _refresh(self) -> None:
        self.label.setText(f"{self._value} {self._unit}".strip())
        self.minus_btn.setEnabled(self._value > self._min)
        self.plus_btn.setEnabled(self._value < self._max)


class ClickableLabel(QLabel):
    clicked = Signal()

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self._clickable = False

    def set_clickable(self, on: bool) -> None:
        self._clickable = on
        self.setCursor(Qt.CursorShape.PointingHandCursor if on else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event) -> None:
        if self._clickable and event.button() == Qt.MouseButton.LeftButton:
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
        super().mouseReleaseEvent(event)


class Toast(QLabel):
    """面板内悬浮提示，淡入淡出，不挡鼠标。"""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(180)
        self._anim.finished.connect(self._on_anim_finished)
        self._hiding = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self.hide()

    def show_message(self, text: str, duration_ms: int = 2000) -> None:
        self._hiding = False
        self.setText(text)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(duration_ms)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        x = (parent.width() - self.width()) // 2
        y = 66
        self.move(max(12, x), y)

    def _fade_out(self) -> None:
        self._hiding = True
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        if self._hiding and self._effect.opacity() <= 0.01:
            self.hide()


class ResizeGrip(QWidget):
    """右下角缩放手柄（无边框窗口用）。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip("拖动调整窗口大小")
        self._start_global: QPoint | None = None
        self._start_size = QSize()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    _hover = False

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._start_global = event.globalPosition().toPoint()
            self._start_size = self.window().size()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._start_global is None:
            return
        delta = event.globalPosition().toPoint() - self._start_global
        win = self.window()
        screen = win.screen()
        avail = screen.availableGeometry() if screen else None
        max_w = min(880, avail.width() - 24) if avail else 880
        max_h = min(1400, avail.height() - 24) if avail else 1400
        new_w = max(448, min(max_w, self._start_size.width() + delta.x()))
        new_h = max(580, min(max_h, self._start_size.height() + delta.y()))
        win.resize(new_w, new_h)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._start_global = None
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = QColor(theme.ACCENT if self._hover else "#3A4B6B")
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        w, h = self.width(), self.height()
        for off in (5, 10, 15):
            p.drawLine(QPointF(w - off, h - 5), QPointF(w - 5, h - off))
        p.end()


def repolish(widget: QWidget) -> None:
    """动态属性变化后刷新样式。"""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_dynamic(widget: QWidget, prop: str, value) -> None:
    if widget.property(prop) != value:
        widget.setProperty(prop, value)
        repolish(widget)
