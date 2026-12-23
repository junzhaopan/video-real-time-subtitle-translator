"""主面板：状态、语言方向、开始/暂停、台词卡片列表与导出入口。"""
from __future__ import annotations

import time

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.config import DIRECTIONS, ENGINES

from . import theme
from .widgets import (
    ClickableLabel,
    IconButton,
    ResizeGrip,
    StatusPill,
    Toast,
    repolish,
    set_dynamic,
)

SHADOW_MARGIN = 18
DEFAULT_W, DEFAULT_H = 478, 780
MIN_WIN_W, MIN_WIN_H = 448, 580

_ENGINE_CHIP = {
    "local": ("\uE72E", "本地离线", "local"),
    "online": ("\uE774", "在线翻译", "online"),
    "deepl": ("\uE945", "DeepL", "keyed"),
    "openai": ("\uE945", "OpenAI 兼容", "keyed"),
}


class _PanelRoot(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PanelRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.grip: ResizeGrip | None = None
        self.toast: Toast | None = None

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.grip is not None:
            self.grip.move(self.width() - self.grip.width() - 3, self.height() - self.grip.height() - 3)
            self.grip.raise_()
        if self.toast is not None:
            self.toast.reposition()
            self.toast.raise_()


class TitleBar(QWidget):
    pinToggled = Signal(bool)
    settingsRequested = Signal()
    minimizeRequested = Signal()
    closeRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(62)
        self._press_global: QPoint | None = None
        self._win_pos = QPoint()

        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 10, 12, 6)
        lay.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(34))
        logo.setFixedSize(34, 34)
        logo.setScaledContents(True)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)
        self.title = QLabel("字幕同传")
        self.title.setObjectName("AppTitle")
        self.tagline = QLabel("实时视频字幕翻译 · 本机运行")
        self.tagline.setObjectName("AppTagline")
        title_col.addStretch(1)
        title_col.addWidget(self.title)
        title_col.addWidget(self.tagline)
        title_col.addStretch(1)

        self.status_pill = StatusPill()

        self.pin_btn = IconButton("\uE718", "面板置顶（开/关）", size=30, checkable=True)
        self.pin_btn.setChecked(True)
        self.settings_btn = IconButton("\uE713", "设置", size=30)
        self.min_btn = IconButton("\uE921", "最小化", size=30)
        self.close_btn = IconButton("\uE8BB", "退出程序", size=30, checked_color="#F87171")
        self.close_btn.setProperty("danger", True)

        right = QHBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(2)
        right.addWidget(self.pin_btn)
        right.addWidget(self.settings_btn)
        right.addSpacing(4)
        right.addWidget(self.min_btn)
        right.addWidget(self.close_btn)

        lay.addWidget(logo)
        lay.addLayout(title_col)
        lay.addStretch(1)
        lay.addWidget(self.status_pill)
        lay.addSpacing(4)
        lay.addLayout(right)

        self.pin_btn.toggled.connect(self.pinToggled)
        self.settings_btn.clicked.connect(self.settingsRequested)
        self.min_btn.clicked.connect(self.minimizeRequested)
        self.close_btn.clicked.connect(self.closeRequested)

    # 拖动窗口
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global = event.globalPosition().toPoint()
            self._win_pos = self.window().pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._press_global is not None and event.buttons() & Qt.MouseButton.LeftButton:
            delta = event.globalPosition().toPoint() - self._press_global
            self.window().move(self._win_pos + delta)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._press_global = None
        super().mouseReleaseEvent(event)


class _EmptyArt(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(108, 108)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = 54.0, 54.0
        # 外层光晕
        for radius, alpha in ((52, 20), (40, 26), (31, 34)):
            c = QColor(theme.ACCENT)
            c.setAlpha(alpha)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))
        # 渐变主体
        rect = QRectF(28, 28, 52, 52)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor("#5C8BFF"))
        grad.setColorAt(1.0, QColor("#8F62F8"))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(rect, 16, 16)
        # 高光
        hi = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        hi.setColorAt(0.0, QColor(255, 255, 255, 46))
        hi.setColorAt(0.55, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(hi))
        p.drawRoundedRect(rect, 16, 16)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(theme.font(25, 700))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "译")
        # 装饰小点
        p.setPen(Qt.PenStyle.NoPen)
        c1 = QColor("#5EEAD4")
        c1.setAlpha(210)
        p.setBrush(c1)
        p.drawEllipse(QRectF(84, 22, 6, 6))
        c2 = QColor("#A78BFA")
        c2.setAlpha(200)
        p.setBrush(c2)
        p.drawEllipse(QRectF(16, 76, 5, 5))
        c3 = QColor("#FBBF24")
        c3.setAlpha(180)
        p.setBrush(c3)
        p.drawEllipse(QRectF(88, 82, 4, 4))
        p.end()


class EmptyState(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("EmptyState")
        self.setMinimumHeight(320)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 20, 16, 20)
        lay.setSpacing(8)
        lay.addStretch(1)
        art = _EmptyArt()
        lay.addWidget(art, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(4)
        title = QLabel("等待第一句台词")
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(title)
        desc = QLabel("把选区框对准视频里的字幕，点击「开始监听」\n监听时选区框自动隐藏，原文与译文按顺序出现在这里")
        desc.setObjectName("EmptyDesc")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)
        lay.addWidget(desc)
        lay.addStretch(1)


class SubtitleCard(QFrame):
    copyRequested = Signal(int)
    retryRequested = Signal(int)

    def __init__(self, item: dict, font_px: int, index: int, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.item_id: int = item["id"]
        self.original_text: str = item["original"]
        self.translation: str = ""
        self.provider: str = ""
        self.error: str = ""
        self.status: str = "pending"
        self._font_px = int(font_px)
        self._index = index

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 13)
        lay.setSpacing(5)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(7)
        self.index_chip = QLabel(f"#{index:02d}" if index < 100 else f"#{index}")
        self.index_chip.setObjectName("IndexChip")
        self.time_label = QLabel(time.strftime("%H:%M:%S", time.localtime(item["ts"])))
        self.time_label.setObjectName("TimeLabel")
        self.provider_tag = QLabel("")
        self.provider_tag.setObjectName("ProviderTag")
        self.provider_tag.hide()
        self.copy_btn = IconButton("\uE8C8", "复制本句（原文 + 译文）", size=24, glyph_px=11)
        self.copy_btn.hide()

        header.addWidget(self.index_chip)
        header.addWidget(self.time_label)
        header.addWidget(self.provider_tag)
        header.addStretch(1)
        header.addWidget(self.copy_btn)

        self.original_label = QLabel(self.original_text)
        self.original_label.setObjectName("OriginalLabel")
        self.original_label.setWordWrap(True)
        self.original_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.original_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)

        self.trans_label = ClickableLabel("翻译中…")
        self.trans_label.setObjectName("TranslatedLabel")
        self.trans_label.setWordWrap(True)
        self.trans_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.trans_label.setProperty("state", "pending")

        lay.addLayout(header)
        lay.addWidget(self.original_label)
        lay.addWidget(self.trans_label)

        self.copy_btn.clicked.connect(lambda: self.copyRequested.emit(self.item_id))
        self.trans_label.clicked.connect(self._on_trans_click)
        self._apply_font()

    # ---- 字体 / 样式 ----
    def _apply_font(self) -> None:
        weight = 600 if self.status == "done" else 400
        self.trans_label.setFont(theme.font(self._font_px, weight))

    def set_font_px(self, px: int) -> None:
        self._font_px = int(px)
        self._apply_font()

    def _set_trans_state(self, state: str) -> None:
        set_dynamic(self.trans_label, "state", state)

    # ---- 状态更新 ----
    def set_original(self, text: str) -> None:
        self.original_text = text
        if self.original_label.text() != text:
            self.original_label.setText(text)

    def set_pending(self) -> None:
        self.status = "pending"
        self.error = ""
        self.copy_btn.hide()
        self.provider_tag.hide()
        self.trans_label.setText("翻译中…")
        self.trans_label.set_clickable(False)
        self._set_trans_state("pending")
        self._apply_font()

    def set_translation(self, text: str, provider: str) -> None:
        self.status = "done"
        self.translation = text
        self.provider = provider
        self.error = ""
        self.trans_label.setText(text)
        self.trans_label.set_clickable(False)
        self._set_trans_state("ok")
        self._apply_font()
        self.provider_tag.setText(provider)
        self.provider_tag.show()
        self.copy_btn.show()

    def set_failed(self, error: str) -> None:
        self.status = "failed"
        self.translation = ""
        self.error = error
        self.copy_btn.hide()
        self.provider_tag.hide()
        short = error if len(error) <= 90 else error[:88] + "…"
        self.trans_label.setText(f"翻译失败 · 点击重试\n{short}")
        self.trans_label.set_clickable(True)
        self._set_trans_state("failed")
        self._apply_font()

    def _on_trans_click(self) -> None:
        if self.status == "failed":
            self.retryRequested.emit(self.item_id)


class _Segmented(QWidget):
    changed = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SegWrap")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        labels = {"zh2en": "中 → 英", "en2zh": "英 → 中", "auto": "自动"}
        for key in ("zh2en", "en2zh", "auto"):
            btn = QPushButton(labels[key])
            btn.setObjectName("SegBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            lay.addWidget(btn)
        self._buttons["zh2en"].setChecked(True)

    def set_value(self, key: str) -> None:
        btn = self._buttons.get(key)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)


class TranslationPanel(QWidget):
    toggleRequested = Signal()
    clearRequested = Signal()
    exportRequested = Signal()
    copyAllRequested = Signal()
    directionChanged = Signal(str)
    settingsRequested = Signal()
    retryRequested = Signal(int)
    closeRequested = Signal()
    pinChanged = Signal(bool)
    cardCopied = Signal(int)

    def __init__(self, config) -> None:
        super().__init__()
        self._cfg = config
        self._pinned = bool(config.panel_on_top)
        self._running = False
        self._cards: dict[int, SubtitleCard] = {}
        self._order: list[int] = []
        self._auto_scroll = True
        self._font_px = int(config.font_size)
        self._state = "idle"
        self._detail_text = "识别：待机"

        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        if self._pinned:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("字幕同传")
        self.setMinimumSize(MIN_WIN_W, MIN_WIN_H)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW_MARGIN, SHADOW_MARGIN - 4, SHADOW_MARGIN, SHADOW_MARGIN + 4)
        outer.setSpacing(0)

        self.root = _PanelRoot(self)
        outer.addWidget(self.root)
        shadow = QGraphicsDropShadowEffect(self.root)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 170))
        self.root.setGraphicsEffect(shadow)

        root_lay = QVBoxLayout(self.root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1) 标题栏
        self.title_bar = TitleBar(self.root)
        root_lay.addWidget(self.title_bar)

        # 2) 控制区
        controls = QWidget(self.root)
        c_lay = QVBoxLayout(controls)
        c_lay.setContentsMargins(18, 4, 18, 12)
        c_lay.setSpacing(10)

        row1 = QHBoxLayout()
        row1.setContentsMargins(0, 0, 0, 0)
        row1.setSpacing(8)
        self.seg = _Segmented()
        self.seg.set_value(config.direction)
        self.engine_chip = QPushButton("本地离线")
        self.engine_chip.setObjectName("EngineChip")
        self.engine_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.engine_chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.engine_chip.setToolTip("翻译引擎（点击打开设置）")
        row1.addWidget(self.seg)
        row1.addStretch(1)
        row1.addWidget(self.engine_chip)
        c_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setContentsMargins(0, 0, 0, 0)
        row2.setSpacing(8)
        self.primary_btn = QPushButton(" 开始监听")
        self.primary_btn.setObjectName("PrimaryBtn")
        self.primary_btn.setFixedHeight(42)
        self.primary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.primary_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.primary_btn.setIconSize(QSize(14, 14))
        self.primary_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.clear_btn = self._ghost_icon_btn("\uE74D", "清空记录", 42)
        self.export_btn = self._ghost_icon_btn("\uE74E", "导出为 TXT 文件", 42)
        self.copy_all_btn = self._ghost_icon_btn("\uE8C8", "复制全部台词", 42)
        row2.addWidget(self.primary_btn, 1)
        row2.addWidget(self.clear_btn)
        row2.addWidget(self.export_btn)
        row2.addWidget(self.copy_all_btn)
        c_lay.addLayout(row2)
        root_lay.addWidget(controls)

        div1 = QFrame()
        div1.setObjectName("HeaderDivider")
        div1.setFrameShape(QFrame.Shape.NoFrame)
        div1.setFixedHeight(1)
        root_lay.addWidget(div1)

        # 3) 列表标题行
        list_head = QWidget(self.root)
        lh = QHBoxLayout(list_head)
        lh.setContentsMargins(18, 10, 18, 4)
        lh.setSpacing(8)
        self.list_title = QLabel("台词记录")
        self.list_title.setObjectName("SectionLabel")
        self.count_chip = QLabel("0 条")
        self.count_chip.setObjectName("CountChip")
        self.list_hint = QLabel("新台词在底部 · 自动跟随")
        self.list_hint.setObjectName("HintLabel")
        lh.addWidget(self.list_title)
        lh.addWidget(self.count_chip)
        lh.addStretch(1)
        lh.addWidget(self.list_hint)
        root_lay.addWidget(list_head)

        # 4) 滚动列表
        self.scroll = QScrollArea(self.root)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.viewport().setAutoFillBackground(False)
        self.content = QWidget()
        self.content_lay = QVBoxLayout(self.content)
        self.content_lay.setContentsMargins(16, 4, 10, 14)
        self.content_lay.setSpacing(9)
        self.empty_state = EmptyState(self.content)
        self.content_lay.addWidget(self.empty_state, 1)
        self.scroll.setWidget(self.content)
        root_lay.addWidget(self.scroll, 1)

        sb = self.scroll.verticalScrollBar()
        sb.valueChanged.connect(self._on_scroll_value)
        sb.rangeChanged.connect(self._on_scroll_range)

        # 5) 底部状态栏
        footer_div = QFrame()
        footer_div.setObjectName("FooterDivider")
        footer_div.setFrameShape(QFrame.Shape.NoFrame)
        footer_div.setFixedHeight(1)
        root_lay.addWidget(footer_div)
        footer = QWidget(self.root)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(18, 8, 26, 9)
        fl.setSpacing(6)
        self.footer_left = QLabel(self._detail_text)
        self.footer_left.setObjectName("FooterLabel")
        self.footer_right = QLabel("数据不出本机")
        self.footer_right.setObjectName("FooterLabel")
        fl.addWidget(self.footer_left)
        fl.addStretch(1)
        fl.addWidget(self.footer_right)
        root_lay.addWidget(footer)

        # 轻提示 + 缩放手柄
        self.toast = Toast(self.root)
        self.root.toast = self.toast
        self.grip = ResizeGrip(self.root)
        self.root.grip = self.grip

        # 信号连接
        self.primary_btn.clicked.connect(self.toggleRequested)
        self.clear_btn.clicked.connect(self.clearRequested)
        self.export_btn.clicked.connect(self.exportRequested)
        self.copy_all_btn.clicked.connect(self.copyAllRequested)
        self.seg.changed.connect(self.directionChanged)
        self.engine_chip.clicked.connect(self.settingsRequested)
        self.title_bar.settingsRequested.connect(self.settingsRequested)
        self.title_bar.minimizeRequested.connect(self.showMinimized)
        self.title_bar.closeRequested.connect(self.closeRequested)
        self.title_bar.pinToggled.connect(self._on_pin_clicked)

        self.set_engine_chip(config.engine)
        self.set_running(False)
        self.refresh_scroll_hint()

    # ------------------------------------------------------------------ 构建辅助
    def _ghost_icon_btn(self, glyph: str, tooltip: str, size: int) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("GhostBtn")
        btn.setFixedSize(size, size)
        btn.setIcon(QIcon(theme.glyph_pixmap(glyph, 15, QColor("#B9C7E0"))))
        btn.setIconSize(QSize(16, 16))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.setToolTip(tooltip)
        return btn

    # ------------------------------------------------------------------ 状态
    def set_state(self, state: str, text: str | None = None) -> None:
        self._state = state
        colors = {
            "idle": "#8FA8FF",
            "running": "#5EEAD4",
            "paused": "#F5C26B",
            "error": "#F87171",
        }
        labels = {"idle": "已就绪", "running": "监听中", "paused": "已暂停", "error": "引擎异常"}
        self.title_bar.status_pill.set_state(text or labels.get(state, "已就绪"), colors.get(state, colors["idle"]))
        if state == "error":
            self.footer_right.setText("引擎异常")
        else:
            self.footer_right.setText("数据不出本机")

    def set_running(self, running: bool) -> None:
        self._running = bool(running)
        set_dynamic(self.primary_btn, "running", "true" if running else "false")
        if running:
            self.primary_btn.setText(" 暂停监听")
            self.primary_btn.setIcon(QIcon(theme.glyph_pixmap("\uE769", 14, QColor("#DCE7FF"))))
            self.primary_btn.setToolTip("暂停监听：暂停后选区框会重新显示，可拖动/缩放调整位置")
        else:
            self.primary_btn.setText(" 开始监听")
            self.primary_btn.setIcon(QIcon(theme.glyph_pixmap("\uE768", 14, QColor("#FFFFFF"))))
            self.primary_btn.setToolTip("开始监听：监听时选区框自动隐藏，不遮挡画面；暂停后重新显示以便调整")

    def set_detail(self, text: str) -> None:
        self._detail_text = text
        self.footer_left.setText(text)

    def set_engine_chip(self, engine: str) -> None:
        glyph, label, tone = _ENGINE_CHIP.get(engine, _ENGINE_CHIP["local"])
        color = {"local": "#86EBD8", "online": "#F3CC85", "keyed": "#C4B5FD"}[tone]
        self.engine_chip.setText(" " + label)
        self.engine_chip.setIcon(QIcon(theme.glyph_pixmap(glyph, 12, QColor(color))))
        self.engine_chip.setIconSize(QSize(13, 13))
        if self.engine_chip.property("tone") != tone:
            self.engine_chip.setProperty("tone", tone)
            repolish(self.engine_chip)

    def set_direction(self, direction: str) -> None:
        self.seg.set_value(direction)

    def set_font_size(self, px: int) -> None:
        self._font_px = int(px)
        for card in self._cards.values():
            card.set_font_px(self._font_px)

    def _on_pin_clicked(self, checked: bool) -> None:
        self.set_pinned(checked)
        self.pinChanged.emit(checked)

    def set_pinned(self, pinned: bool) -> None:
        pinned = bool(pinned)
        self.title_bar.pin_btn.blockSignals(True)
        self.title_bar.pin_btn.setChecked(pinned)
        self.title_bar.pin_btn.blockSignals(False)
        if pinned == self._pinned:
            return
        self._pinned = pinned
        geo = self.geometry()
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pinned)
        if was_visible:
            self.show()
            self.setGeometry(geo)

    def is_pinned(self) -> bool:
        return self._pinned

    # ------------------------------------------------------------------ 卡片
    def _update_count(self) -> None:
        n = len(self._cards)
        self.count_chip.setText(f"{n} 条")
        if n == 0:
            self.empty_state.show()
        else:
            self.empty_state.hide()

    def add_card(self, item: dict) -> SubtitleCard:
        index = len(self._order) + 1
        card = SubtitleCard(item, self._font_px, index)
        card.copyRequested.connect(self._on_copy_card)
        card.retryRequested.connect(self.retryRequested)
        self._cards[card.item_id] = card
        self._order.append(card.item_id)
        self.empty_state.hide()
        self.content_lay.addWidget(card)
        self._update_count()

        # 新卡片淡入
        effect = QGraphicsOpacityEffect(card)
        effect.setOpacity(0.0)
        card.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", card)
        anim.setDuration(220)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda c=card: self._clear_card_effect(c))
        anim.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

        QTimer.singleShot(0, self._ensure_bottom)
        return card

    @staticmethod
    def _clear_card_effect(card: SubtitleCard) -> None:
        try:
            if card is not None:
                card.setGraphicsEffect(None)
        except RuntimeError:
            pass

    def _on_copy_card(self, item_id: int) -> None:
        card = self._cards.get(item_id)
        if card is None:
            return
        if card.status == "done" and card.translation:
            text = f"{card.original_text}\n{card.translation}"
        else:
            text = card.original_text
        QGuiApplication.clipboard().setText(text)
        self.toast_show("已复制本句")
        self.cardCopied.emit(item_id)

    def update_original(self, item_id: int, text: str) -> None:
        card = self._cards.get(item_id)
        if card is not None:
            card.set_original(text)

    def set_pending(self, item_id: int) -> None:
        card = self._cards.get(item_id)
        if card is not None:
            card.set_pending()

    def set_translation(self, item_id: int, text: str, provider: str) -> None:
        card = self._cards.get(item_id)
        if card is not None:
            card.set_translation(text, provider)

    def set_failed(self, item_id: int, error: str) -> None:
        card = self._cards.get(item_id)
        if card is not None:
            card.set_failed(error)

    def clear_cards(self) -> None:
        for item_id in list(self._order):
            card = self._cards.pop(item_id, None)
            if card is not None:
                card.setParent(None)
                card.deleteLater()
        self._order.clear()
        self._update_count()
        self._auto_scroll = True
        self.scroll.verticalScrollBar().setValue(0)

    def trim_cards(self, max_cards: int) -> list[int]:
        removed: list[int] = []
        while len(self._order) > max_cards:
            item_id = self._order.pop(0)
            card = self._cards.pop(item_id, None)
            if card is not None:
                card.setParent(None)
                card.deleteLater()
            removed.append(item_id)
        if removed:
            self._reindex()
            self._update_count()
        return removed

    def _reindex(self) -> None:
        for i, item_id in enumerate(self._order, start=1):
            card = self._cards.get(item_id)
            if card is not None:
                card.index_chip.setText(f"#{i:02d}" if i < 100 else f"#{i}")

    def card_texts(self) -> list[dict]:
        """按显示顺序返回卡片快照（供导出/复制全部）。"""
        out: list[dict] = []
        for item_id in self._order:
            card = self._cards.get(item_id)
            if card is not None:
                out.append(
                    {
                        "index": len(out) + 1,
                        "time": card.time_label.text(),
                        "original": card.original_text,
                        "translation": card.translation,
                        "status": card.status,
                        "error": card.error,
                        "provider": card.provider,
                    }
                )
        return out

    # ------------------------------------------------------------------ 滚动 / 提示
    def _on_scroll_value(self, value: int) -> None:
        sb = self.scroll.verticalScrollBar()
        self._auto_scroll = value >= sb.maximum() - 48
        self.refresh_scroll_hint()

    def _on_scroll_range(self, _min: int, maximum: int) -> None:
        if self._auto_scroll:
            self.scroll.verticalScrollBar().setValue(maximum)
        self.refresh_scroll_hint()

    def _ensure_bottom(self) -> None:
        if self._auto_scroll:
            sb = self.scroll.verticalScrollBar()
            sb.setValue(sb.maximum())

    def refresh_scroll_hint(self) -> None:
        sb = self.scroll.verticalScrollBar()
        if self._cards:
            self.list_hint.setVisible(sb.maximum() > 4)
            self.list_hint.setText("新台词在底部 · 自动跟随" if self._auto_scroll else "已向上翻看 · 滚回底部恢复跟随")
        else:
            self.list_hint.setVisible(False)

    def toast_show(self, text: str, duration_ms: int = 1900) -> None:
        self.toast.show_message(text, duration_ms)

    # ------------------------------------------------------------------ 几何
    def default_geometry(self) -> list[int]:
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        w, h = DEFAULT_W, min(DEFAULT_H, (avail.height() - 40) if avail else DEFAULT_H)
        if avail is None:
            return [60, 60, w, h]
        x = avail.right() - w - 10
        y = avail.top() + 24
        return [x, y, max(MIN_WIN_W, w), max(MIN_WIN_H, h)]

    def restore_geometry(self, rect: list[int] | None) -> None:
        geo = None
        if rect and len(rect) == 4:
            x, y, w, h = (int(v) for v in rect)
            w = max(MIN_WIN_W, min(920, w))
            h = max(MIN_WIN_H, min(1600, h))
            candidate = [x, y, w, h]
            # 至少有 160×120 的可视区域落在某块屏幕内
            for screen in QGuiApplication.screens():
                avail = screen.availableGeometry()
                inter_w = min(x + w, avail.right() + 1) - max(x, avail.left())
                inter_h = min(y + h, avail.bottom() + 1) - max(y, avail.top())
                if inter_w >= 160 and inter_h >= 120:
                    geo = candidate
                    break
        if geo is None:
            geo = self.default_geometry()
        self.setGeometry(*geo)

    def geometry_list(self) -> list[int]:
        g = self.geometry()
        return [g.x(), g.y(), g.width(), g.height()]

    def bring_to_front(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        # 关闭动作统一交给控制器（保存配置并退出）
        event.ignore()
        self.closeRequested.emit()
