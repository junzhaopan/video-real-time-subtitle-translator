"""设置对话框：翻译引擎、识别判定参数、显示选项。"""
from __future__ import annotations

import copy

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.config import (
    AppConfig,
    ENGINES,
    LOCAL_MODEL_DIRS,
    local_model_status,
)

from . import theme
from .widgets import IconButton, Stepper, Switch

_ENGINE_ORDER = ["local", "online", "deepl", "openai"]
_ENGINE_CARD_LABELS = {
    "local": "本地离线模型",
    "online": "在线翻译（免 Key）",
    "deepl": "DeepL API",
    "openai": "OpenAI 兼容接口",
}


class _DialogTitle(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._press: QPoint | None = None
        self._pos = QPoint()
        self.setFixedHeight(56)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(22, 12, 12, 2)
        lay.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(26))
        logo.setFixedSize(26, 26)
        title = QLabel("设置")
        title.setObjectName("DialogTitle")
        cap = QLabel("字幕同传")
        cap.setObjectName("DialogCaption")
        self.close_btn = IconButton("\uE8BB", "关闭", size=30)
        lay.addWidget(logo)
        lay.addWidget(title)
        lay.addSpacing(2)
        lay.addWidget(cap)
        lay.addStretch(1)
        lay.addWidget(self.close_btn)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.globalPosition().toPoint()
            self._pos = self.window().pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._press is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(self._pos + event.globalPosition().toPoint() - self._press)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._press = None
        super().mouseReleaseEvent(event)


def _row(label_text: str, hint_text: str, right: QWidget) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 2, 0, 2)
    lay.setSpacing(12)
    col = QVBoxLayout()
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(1)
    lbl = QLabel(label_text)
    lbl.setObjectName("FieldLabel")
    col.addWidget(lbl)
    if hint_text:
        hint = QLabel(hint_text)
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        col.addWidget(hint)
    lay.addLayout(col, 1)
    lay.addWidget(right, 0, Qt.AlignmentFlag.AlignVCenter)
    return w


def _section(title: str) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 10, 0, 0)
    lay.setSpacing(8)
    bar = QFrame()
    bar.setFixedSize(3, 12)
    bar.setStyleSheet(
        "background-color: #6D8BFF; border-radius: 1px; border: none;"
    )
    lbl = QLabel(title)
    lbl.setObjectName("SectionTitle")
    lay.addWidget(bar)
    lay.addWidget(lbl)
    lay.addStretch(1)
    return w


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("DialogDivider")
    line.setFrameShape(QFrame.Shape.NoFrame)
    line.setFixedHeight(1)
    return line


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._cfg = copy.copy(config)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setWindowTitle("设置")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 16)
        outer.setSpacing(0)
        root = QWidget()
        root.setObjectName("DialogRoot")
        root.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer.addWidget(root)
        shadow = QGraphicsDropShadowEffect(root)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 180))
        root.setGraphicsEffect(shadow)

        root_lay = QVBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        self.title = _DialogTitle()
        self.title.close_btn.clicked.connect(self.reject)
        root_lay.addWidget(self.title)

        # ---------- 可滚动内容 ----------
        scroll = QScrollArea()
        scroll.setObjectName("DialogScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setAutoFillBackground(False)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(22, 4, 22, 8)
        lay.setSpacing(8)

        # ---- 翻译引擎 ----
        lay.addWidget(_section("翻译引擎"))
        grid = QGridLayout()
        grid.setContentsMargins(0, 2, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self._engine_group = QButtonGroup(self)
        self._engine_group.setExclusive(True)
        self._engine_buttons: dict[str, QPushButton] = {}
        for i, key in enumerate(_ENGINE_ORDER):
            btn = QPushButton(_ENGINE_CARD_LABELS[key])
            btn.setObjectName("OptionCard")
            btn.setCheckable(True)
            btn.setFixedHeight(38)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(self._on_engine_changed)
            self._engine_group.addButton(btn)
            self._engine_buttons[key] = btn
            grid.addWidget(btn, i // 2, i % 2)
        lay.addLayout(grid)

        detail = QFrame()
        detail.setStyleSheet(
            "QFrame#EngineDetail { background-color: #0D1423; border: 1px solid #1E2B43; border-radius: 12px; }"
        )
        detail.setObjectName("EngineDetail")
        d_lay = QVBoxLayout(detail)
        d_lay.setContentsMargins(13, 11, 13, 11)
        d_lay.setSpacing(4)
        self.stack = QStackedWidget()
        d_lay.addWidget(self.stack)
        lay.addWidget(detail)

        # -- 本地离线
        page_local = QWidget()
        pl = QVBoxLayout(page_local)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(5)
        status = local_model_status()
        for key in ("zh2en", "en2zh"):
            name = "中 → 英" if key == "zh2en" else "英 → 中"
            ok = status.get(key, False)
            chip = (
                "<span style='color:#74E5CF;'>● 已就绪</span>"
                if ok
                else "<span style='color:#F58C8C;'>● 缺失</span>"
            )
            row = QLabel(
                f"<span style='color:#DCE6F7;'>{name}</span>"
                f"<span style='color:#64738F;'> · models/{LOCAL_MODEL_DIRS[key]}</span>&nbsp;&nbsp;{chip}"
            )
            row.setStyleSheet("font-size: 12px;")
            pl.addWidget(row)
        hint = QLabel("opus-mt 中英双向模型（CTranslate2 int8）随软件放在 models/ 目录，完全本机推理，断网可用，不访问任何第三方接口。")
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        pl.addWidget(hint)
        self.stack.addWidget(page_local)

        # -- 在线翻译
        page_online = QWidget()
        po = QVBoxLayout(page_online)
        po.setContentsMargins(0, 0, 0, 0)
        po.setSpacing(5)
        n1 = QLabel("必应网页翻译为主，MyMemory 为备援；某个失效会自动冷却并切换，译文带本地缓存。")
        n1.setObjectName("StatusInfo")
        n1.setWordWrap(True)
        n2 = QLabel("选择此项后，字幕原文会发送给上述第三方翻译服务；需要联网，接口可能因对方改版或限流而暂时不可用。")
        n2.setObjectName("FieldHint")
        n2.setWordWrap(True)
        po.addWidget(n1)
        po.addWidget(n2)
        self.stack.addWidget(page_online)

        # -- DeepL
        page_deepl = QWidget()
        pd = QVBoxLayout(page_deepl)
        pd.setContentsMargins(0, 0, 0, 0)
        pd.setSpacing(6)
        l1 = QLabel("DeepL API Key")
        l1.setObjectName("FieldLabel")
        self.deepl_key = QLineEdit()
        self.deepl_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.deepl_key.setPlaceholderText("粘贴 DeepL API Key（免费版通常以 :fx 结尾）")
        pd.addWidget(l1)
        pd.addWidget(self.deepl_key)
        h1 = QLabel("会自动区分免费版 / 专业版接口地址；字幕原文会发送给 DeepL。")
        h1.setObjectName("FieldHint")
        h1.setWordWrap(True)
        pd.addWidget(h1)
        self.stack.addWidget(page_deepl)

        # -- OpenAI 兼容
        page_openai = QWidget()
        pg = QGridLayout(page_openai)
        pg.setContentsMargins(0, 0, 0, 0)
        pg.setHorizontalSpacing(8)
        pg.setVerticalSpacing(5)
        self.openai_base = QLineEdit()
        self.openai_base.setPlaceholderText("https://api.openai.com/v1")
        self.openai_key = QLineEdit()
        self.openai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_key.setPlaceholderText("sk-...")
        self.openai_model = QLineEdit()
        self.openai_model.setPlaceholderText("gpt-4o-mini / deepseek-chat ...")
        for r, (txt, edit) in enumerate(
            (("Base URL", self.openai_base), ("API Key", self.openai_key), ("模型名", self.openai_model))
        ):
            lbl = QLabel(txt)
            lbl.setObjectName("FieldLabel")
            pg.addWidget(lbl, r, 0)
            pg.addWidget(edit, r, 1)
        pg.setColumnStretch(1, 1)
        h2 = QLabel("兼容 OpenAI /chat/completions 的服务均可（OpenAI、DeepSeek、通义、Ollama 等）；字幕原文会发送给该服务。")
        h2.setObjectName("FieldHint")
        h2.setWordWrap(True)
        pg.addWidget(h2, 3, 0, 1, 2)
        self.stack.addWidget(page_openai)

        # ---- 识别与字幕判定 ----
        lay.addWidget(_section("识别与字幕判定"))
        self.interval_stepper = Stepper(self._cfg.interval_ms, 80, 600, 20, "ms")
        self.stable_stepper = Stepper(self._cfg.stable_ms, 150, 1000, 50, "ms")
        self.disappear_stepper = Stepper(self._cfg.disappear_ms, 600, 4000, 100, "ms")
        lay.addWidget(_row("抓屏间隔", "每隔多久截取一次选区做识别；越小越跟手，也越吃 CPU", self.interval_stepper))
        lay.addWidget(_row("文字稳定确认", "同一段字幕连续稳定这么久才判定为一句，过滤半截字幕和闪烁", self.stable_stepper))
        lay.addWidget(_row("字幕消失判定", "字幕消失超过这么久才视为一句结束，避免换行/淡入淡出时拆句", self.disappear_stepper))

        # ---- 显示 ----
        lay.addWidget(_section("显示"))
        self.font_stepper = Stepper(self._cfg.font_size, 13, 26, 1, "px")
        self.cards_stepper = Stepper(self._cfg.max_cards, 30, 1000, 50, "条")
        self.pin_switch = Switch(self._cfg.panel_on_top)
        lay.addWidget(_row("译文字号", "台词列表里译文文字的大小", self.font_stepper))
        lay.addWidget(_row("最多保留台词", "超出后自动移除最早的记录，避免长视频占用过多内存", self.cards_stepper))
        lay.addWidget(_row("翻译面板置顶", "让主面板始终显示在其他窗口上方", self.pin_switch))

        lay.addStretch(1)
        scroll.setWidget(content)
        root_lay.addWidget(scroll, 1)

        # ---------- 底部按钮 ----------
        foot = QWidget()
        f_lay = QVBoxLayout(foot)
        f_lay.setContentsMargins(22, 4, 22, 16)
        f_lay.setSpacing(8)
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #F58C8C; font-size: 11px;")
        self.error_label.hide()
        f_lay.addWidget(self.error_label)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.reset_btn = QPushButton("恢复默认")
        self.reset_btn.setObjectName("GhostBtn")
        self.reset_btn.setFixedHeight(38)
        self.reset_btn.setMinimumWidth(88)
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("GhostBtn")
        self.cancel_btn.setFixedHeight(38)
        self.cancel_btn.setMinimumWidth(78)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.save_btn = QPushButton("保存设置")
        self.save_btn.setObjectName("PrimaryBtn")
        self.save_btn.setFixedHeight(38)
        self.save_btn.setMinimumWidth(108)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_row.addWidget(self.reset_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        f_lay.addLayout(btn_row)
        root_lay.addWidget(foot)

        self.reset_btn.clicked.connect(self._reset_defaults)
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn.clicked.connect(self._on_save)

        self._load_from_cfg(self._cfg)

        # 尺寸：宽度固定，高度随屏幕可用高度自适应
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 900
        self.setFixedSize(566, max(560, min(808, avail_h - 48)))
        if parent is not None:
            geo = parent.geometry()
            self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)
            # 避免跑出屏幕
            if screen is not None:
                a = screen.availableGeometry()
                x = max(a.left() + 8, min(self.x(), a.right() - self.width() - 8))
                y = max(a.top() + 8, min(self.y(), a.bottom() - self.height() - 8))
                self.move(x, y)

    # ------------------------------------------------------------------
    def _engine(self) -> str:
        for key, btn in self._engine_buttons.items():
            if btn.isChecked():
                return key
        return "local"

    def _set_engine(self, engine: str) -> None:
        key = engine if engine in self._engine_buttons else "local"
        self._engine_buttons[key].setChecked(True)
        self.stack.setCurrentIndex(_ENGINE_ORDER.index(key))

    def _on_engine_changed(self) -> None:
        self._set_engine(self._engine())
        self.error_label.hide()

    def _load_from_cfg(self, cfg: AppConfig) -> None:
        self._set_engine(cfg.engine)
        self.deepl_key.setText(cfg.deepl_key)
        self.openai_base.setText(cfg.openai_base)
        self.openai_key.setText(cfg.openai_key)
        self.openai_model.setText(cfg.openai_model)
        self.interval_stepper.setValue(cfg.interval_ms)
        self.stable_stepper.setValue(cfg.stable_ms)
        self.disappear_stepper.setValue(cfg.disappear_ms)
        self.font_stepper.setValue(cfg.font_size)
        self.cards_stepper.setValue(cfg.max_cards)
        self.pin_switch.setChecked(bool(cfg.panel_on_top))
        self.error_label.hide()

    def _reset_defaults(self) -> None:
        defaults = AppConfig()
        # 保留用户当前已填写的密钥与接口信息，只重置引擎与各类参数
        defaults.deepl_key = self.deepl_key.text().strip()
        defaults.openai_base = self.openai_base.text().strip() or defaults.openai_base
        defaults.openai_key = self.openai_key.text().strip()
        defaults.openai_model = self.openai_model.text().strip() or defaults.openai_model
        self._load_from_cfg(defaults)

    def _on_save(self) -> None:
        engine = self._engine()
        if engine == "deepl" and not self.deepl_key.text().strip():
            self._show_error("已选择 DeepL，请填写 API Key；如果不想联网，请改选「本地离线模型」。")
            return
        if engine == "openai":
            if not self.openai_key.text().strip():
                self._show_error("已选择 OpenAI 兼容接口，请填写 API Key；如果不想联网，请改选「本地离线模型」。")
                return
            if not self.openai_base.text().strip():
                self._show_error("请填写 Base URL（例如 https://api.openai.com/v1）。")
                return
        self.accept()

    def _show_error(self, text: str) -> None:
        self.error_label.setText(text)
        self.error_label.show()

    def result_config(self) -> AppConfig:
        cfg = copy.copy(self._cfg)
        cfg.engine = self._engine()
        cfg.deepl_key = self.deepl_key.text().strip()
        cfg.openai_base = self.openai_base.text().strip() or "https://api.openai.com/v1"
        cfg.openai_key = self.openai_key.text().strip()
        cfg.openai_model = self.openai_model.text().strip() or "gpt-4o-mini"
        cfg.interval_ms = self.interval_stepper.value()
        cfg.stable_ms = self.stable_stepper.value()
        cfg.disappear_ms = self.disappear_stepper.value()
        cfg.font_size = self.font_stepper.value()
        cfg.max_cards = self.cards_stepper.value()
        cfg.panel_on_top = self.pin_switch.isChecked()
        return cfg
