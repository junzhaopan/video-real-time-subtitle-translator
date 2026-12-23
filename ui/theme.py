"""视觉主题：配色、字体、图标绘制与小部件样式表。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

UI_FONT = "Microsoft YaHei UI"
UI_FONT_FALLBACK = "Segoe UI"
ICON_FONT = "Segoe MDL2 Assets"
MONO_FONT = "Consolas"

# ---- 颜色 -----------------------------------------------------------------
BG = "#0D1320"
PANEL_TOP = "#151D2E"
PANEL_BOTTOM = "#0B101B"
SURFACE = "#131B2A"
SURFACE_HOVER = "#172134"
BORDER = "#222F47"
BORDER_STRONG = "#33486E"
TEXT = "#EDF3FF"
TEXT_SECONDARY = "#9AA9C4"
TEXT_MUTED = "#64738F"
ACCENT = "#6D8BFF"
ACCENT_2 = "#8B5CF6"
TEAL = "#5EEAD4"
SUCCESS = "#5EEAD4"
WARNING = "#FBBF24"
DANGER = "#F87171"
AMBER = "#F5C26B"

# 状态配色：idle 蓝紫 / running 青绿 / paused 琥珀
STATE_COLORS = {
    "idle": QColor("#7C9BFF"),
    "running": QColor("#5EEAD4"),
    "paused": QColor("#F5C26B"),
    "error": QColor("#F87171"),
}


def font(size_px: int, weight: int = 400, family: str = UI_FONT) -> QFont:
    f = QFont(family)
    f.setPixelSize(int(size_px))
    f.setWeight(QFont.Weight(weight))
    return f


def glyph_font(size_px: int) -> QFont:
    f = QFont(ICON_FONT)
    f.setPixelSize(int(size_px))
    return f


def draw_glyph(painter: QPainter, rect: QRectF, glyph: str, color: QColor, size_px: int) -> None:
    painter.save()
    painter.setFont(glyph_font(size_px))
    painter.setPen(QPen(color))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, glyph)
    painter.restore()


def glyph_pixmap(glyph: str, size: int, color: QColor) -> QPixmap:
    """把 Segoe MDL2 字形画成 2x 像素图（用于 QPushButton 的 icon）。"""
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_glyph(p, QRectF(0, 0, size, size), glyph, color, int(size * 0.86))
    p.end()
    return pm


def logo_pixmap(size: int = 30) -> QPixmap:
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(0.5, 0.5, size - 1, size - 1)
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor("#5C8BFF"))
    grad.setColorAt(1.0, QColor("#9061F9"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(rect, size * 0.28, size * 0.28)
    # 顶部高光
    hi = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    hi.setColorAt(0.0, QColor(255, 255, 255, 46))
    hi.setColorAt(0.5, QColor(255, 255, 255, 0))
    p.setBrush(QBrush(hi))
    p.drawRoundedRect(rect, size * 0.28, size * 0.28)
    p.setPen(QColor("#FFFFFF"))
    p.setFont(font(int(size * 0.52), 700))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "译")
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128):
        pm = logo_pixmap(s)
        icon.addPixmap(pm)
    return icon


def dot_pixmap(color: QColor, size: int = 10, ring: bool = True) -> QPixmap:
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if ring:
        halo = QColor(color)
        halo.setAlpha(56)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QRectF(0, 0, size, size))
        inner = QRectF(size * 0.24, size * 0.24, size * 0.52, size * 0.52)
    else:
        inner = QRectF(0, 0, size, size)
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(inner)
    p.end()
    return pm


def app_qss() -> str:
    return f"""
* {{
    font-family: "{UI_FONT}", "{UI_FONT_FALLBACK}", sans-serif;
}}
QLabel {{ color: {TEXT}; background: transparent; }}
QToolTip {{
    background-color: #1B2538; color: #E9F0FF; border: 1px solid #36496C;
    border-radius: 6px; padding: 5px 8px; font-size: 12px;
}}

/* ---------------- 主面板 ---------------- */
QWidget#PanelRoot {{
    background: qlineargradient(x1:0, y1:0, x2:0.7, y2:1,
        stop:0 {PANEL_TOP}, stop:0.5 #101727, stop:1 {PANEL_BOTTOM});
    border: 1px solid #26344F;
    border-radius: 18px;
}}
QLabel#AppTitle {{ color: #F4F7FE; font-size: 15px; font-weight: bold; }}
QLabel#AppTagline {{ color: {TEXT_MUTED}; font-size: 10px; }}
QLabel#SectionLabel {{ color: #B8C6DF; font-size: 12px; font-weight: bold; }}
QLabel#HintLabel {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#CountChip {{
    background-color: rgba(109, 139, 255, 30); color: #A7BBFF;
    border-radius: 7px; padding: 1px 7px; font-size: 10px; font-weight: bold;
}}
QLabel#FooterLabel {{ color: {TEXT_MUTED}; font-size: 10px; }}
QLabel#EmptyTitle {{ color: #DCE6F7; font-size: 14px; font-weight: bold; }}
QLabel#EmptyDesc {{ color: {TEXT_MUTED}; font-size: 11px; }}

QFrame#HeaderDivider {{ background-color: #1C2740; max-height: 1px; min-height: 1px; border: none; }}
QFrame#FooterDivider {{ background-color: #172238; max-height: 1px; min-height: 1px; border: none; }}

/* 语言方向分段控件 */
QWidget#SegWrap {{
    background-color: #0D1421; border: 1px solid #22304A; border-radius: 12px;
}}
QPushButton#SegBtn {{
    background: transparent; border: 1px solid transparent; border-radius: 9px;
    color: #8B9AB6; font-size: 12px; font-weight: bold; padding: 5px 13px;
}}
QPushButton#SegBtn:hover {{ color: #D5E0F5; }}
QPushButton#SegBtn:checked {{
    background-color: #24335A; border: 1px solid #4B69C4; color: #FFFFFF;
}}

/* 引擎徽标 */
QPushButton#EngineChip {{
    border-radius: 11px; padding: 5px 12px; font-size: 11px; font-weight: bold;
    border: 1px solid transparent;
}}
QPushButton#EngineChip[tone="local"] {{
    background-color: rgba(94, 234, 212, 26); border-color: rgba(94, 234, 212, 70); color: #86EBD8;
}}
QPushButton#EngineChip[tone="online"] {{
    background-color: rgba(245, 194, 107, 26); border-color: rgba(245, 194, 107, 70); color: #F3CC85;
}}
QPushButton#EngineChip[tone="keyed"] {{
    background-color: rgba(139, 92, 246, 34); border-color: rgba(139, 92, 246, 90); color: #C4B5FD;
}}
QPushButton#EngineChip:hover {{ border-color: rgba(255, 255, 255, 70); color: #FFFFFF; }}

/* 主按钮 / 次按钮 */
QPushButton#PrimaryBtn {{
    border: none; border-radius: 12px; color: #FFFFFF; font-size: 14px; font-weight: bold;
    padding: 0 16px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4C78FF, stop:1 #8A5CF6);
}}
QPushButton#PrimaryBtn:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5E87FF, stop:1 #9A70FF);
}}
QPushButton#PrimaryBtn:pressed {{ background: #3F63DE; }}
QPushButton#PrimaryBtn[running="true"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1D2B49, stop:1 #262A55);
    border: 1px solid #4B66B5; color: #DCE7FF;
}}
QPushButton#PrimaryBtn[running="true"]:hover {{ border-color: #6D8BFF; }}
QPushButton#PrimaryBtn:disabled {{ background: #1B2437; color: #5D6B86; }}

QPushButton#GhostBtn {{
    background-color: #131C2C; border: 1px solid #25334C; border-radius: 11px;
    color: #C6D2E7; font-size: 12px; font-weight: bold; padding: 0 12px;
}}
QPushButton#GhostBtn:hover {{ background-color: #1A2639; border-color: #3A5076; color: #FFFFFF; }}
QPushButton#GhostBtn:pressed {{ background-color: #101826; }}

/* 空状态 */
QWidget#EmptyState {{ background: transparent; }}

/* 滚动区 */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{
    background: transparent; width: 8px; margin: 2px 2px 2px 0;
}}
QScrollBar::handle:vertical {{
    background-color: #2A3854; border-radius: 3px; min-height: 34px;
}}
QScrollBar::handle:vertical:hover {{ background-color: #40557D; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

/* ---------------- 台词卡片 ---------------- */
QFrame#Card {{
    background-color: #121A2A; border: 1px solid #1F2C44; border-radius: 14px;
}}
QFrame#Card:hover {{ background-color: #152034; border-color: #31476E; }}
QLabel#IndexChip {{
    background-color: rgba(109, 139, 255, 28); color: #9DB4FF;
    border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: bold;
}}
QLabel#TimeLabel {{ color: #62728F; font-size: 10px; font-family: "{MONO_FONT}"; }}
QLabel#ProviderTag {{ color: #5F7192; font-size: 10px; }}
QLabel#OriginalLabel {{ color: #8C9AB4; font-size: 12px; }}
QLabel#TranslatedLabel {{ color: #F4F8FF; }}
QLabel#TranslatedLabel[state="pending"] {{ color: #7F96CC; }}
QLabel#TranslatedLabel[state="failed"] {{ color: #F58C8C; }}

/* 提示条 */
QLabel#Toast {{
    background-color: #1C2941; border: 1px solid #3A507C; border-radius: 17px;
    padding: 8px 18px; color: #ECF2FF; font-size: 12px;
}}

/* ---------------- 选区框工具栏 ---------------- */
QWidget#OverlayToolbar {{
    background-color: rgba(13, 18, 30, 236);
    border: 1px solid rgba(124, 152, 255, 110);
    border-radius: 12px;
}}
QLabel#OvStatus {{ color: #C9D5EC; font-size: 11px; font-weight: bold; }}
QLabel#OvHint {{ color: #7789A8; font-size: 10px; }}
QPushButton#OvPrimary {{
    border-radius: 8px; padding: 0 11px; font-size: 11px; font-weight: bold; border: none;
    color: #FFFFFF;
}}
QPushButton#OvPrimary[tone="idle"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4C78FF, stop:1 #8A5CF6);
}}
QPushButton#OvPrimary[tone="idle"]:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6289FF, stop:1 #9B72FF);
}}
QPushButton#OvPrimary[tone="running"] {{
    background-color: rgba(94, 234, 212, 30); border: 1px solid rgba(94, 234, 212, 110);
    color: #9AF2E2;
}}
QPushButton#OvPrimary[tone="running"]:hover {{ background-color: rgba(94, 234, 212, 48); }}
QPushButton#OvPrimary[tone="paused"] {{
    background-color: rgba(245, 194, 107, 30); border: 1px solid rgba(245, 194, 107, 100);
    color: #F6D193;
}}
QPushButton#OvPrimary[tone="paused"]:hover {{ background-color: rgba(245, 194, 107, 48); }}
QPushButton#OvGhost {{
    background: transparent; border: none; border-radius: 7px; color: #A9B9D4;
    font-size: 11px; padding: 0 8px;
}}
QPushButton#OvGhost:hover {{ background-color: rgba(255, 255, 255, 18); color: #FFFFFF; }}
QPushButton#OvGhost:disabled {{ color: #4F5D77; }}

/* ---------------- 设置对话框 ---------------- */
QWidget#DialogRoot {{
    background: qlineargradient(x1:0, y1:0, x2:0.6, y2:1,
        stop:0 #151D2E, stop:0.55 #101727, stop:1 #0B101B);
    border: 1px solid #283753;
    border-radius: 18px;
}}
QLabel#DialogTitle {{ color: #F4F7FE; font-size: 16px; font-weight: bold; }}
QLabel#DialogCaption {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#SectionTitle {{ color: #7E92B5; font-size: 11px; font-weight: bold; }}
QLabel#FieldLabel {{ color: #C6D2E7; font-size: 12px; }}
QLabel#FieldHint {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#StatusOk {{ color: #74E5CF; font-size: 12px; }}
QLabel#StatusBad {{ color: #F58C8C; font-size: 12px; }}
QLabel#StatusInfo {{ color: #A9B9D4; font-size: 12px; }}
QLineEdit {{
    background-color: #0C1322; border: 1px solid #24324C; border-radius: 9px;
    padding: 7px 10px; color: #E9EFFA; font-size: 12px;
    selection-background-color: #4C78FF; selection-color: #FFFFFF;
}}
QLineEdit:focus {{ border: 1px solid #5B84FF; }}
QLineEdit:disabled {{ color: #5A6884; background-color: #0F1523; }}
QPushButton#OptionCard {{
    background-color: #0F1626; border: 1px solid #24324C; border-radius: 11px;
    color: #C7D3E8; font-size: 12px; font-weight: bold; text-align: left; padding: 9px 12px;
}}
QPushButton#OptionCard:hover {{ border-color: #3B5179; color: #FFFFFF; }}
QPushButton#OptionCard:checked {{
    background-color: rgba(109, 139, 255, 30); border: 1px solid #6D8BFF; color: #FFFFFF;
}}
QPushButton#StepBtn {{
    background-color: #172133; border: 1px solid #283753; border-radius: 8px;
    color: #C7D3E8; font-size: 14px; font-weight: bold; padding: 0;
}}
QPushButton#StepBtn:hover {{ background-color: #1E2B42; border-color: #3B5179; color: #FFFFFF; }}
QPushButton#StepBtn:pressed {{ background-color: #101826; }}
QLabel#StepValue {{ color: #ECF2FE; font-size: 12px; font-weight: bold; }}
QPushButton#LinkBtn {{
    background: transparent; border: none; color: #8FA9E8; font-size: 12px; text-align: left; padding: 0;
}}
QPushButton#LinkBtn:hover {{ color: #B9CCFF; }}
QFrame#DialogDivider {{ background-color: #1B2740; max-height: 1px; min-height: 1px; border: none; }}
QScrollArea#DialogScroll {{ background: transparent; border: none; }}
"""
