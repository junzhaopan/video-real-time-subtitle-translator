"""模拟视频窗口（仅用于体验/测试，不是软件本体）。

用法：
    1) 先运行：.venv\\Scripts\\python.exe tools\\demo_video.py
    2) 再启动字幕同传：首次启动时默认的选区框正好落在下方字幕带上
    3) 点击「开始监听」，即可看到台词被逐句识别、翻译并排列到主面板

窗口会置顶并循环播放几句中英字幕（约每 2.4 秒换一句），方便测试。
按 Ctrl+C 或关闭终端 / 结束该 python 进程即可退出。
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget

LINES = [
    "今天我们来聊聊人工智能的未来。",
    "别担心，一切都会好起来的。",
    "大家好，欢迎回到我的频道。",
    "这个价格太贵了，能便宜一点吗？",
    "Hello everyone, welcome back to my channel.",
    "Don't worry, everything is going to be okay.",
    "Let's talk about the future of artificial intelligence.",
    "The weather is really nice today, let's go for a walk.",
]


class DemoVideo(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        avail = QGuiApplication.primaryScreen().availableGeometry()
        w = min(880, max(520, avail.width() - 120))
        h = 340
        # 让窗口中心与主面板默认选区（屏幕 74% 高度处）对齐
        win_y = avail.top() + int(avail.height() * 0.62)
        self.sub_center_y = avail.top() + int(avail.height() * 0.74) + 56 - win_y
        self.sub_center_y = max(96, min(h - 60, self.sub_center_y))
        self.setGeometry(
            avail.x() + (avail.width() - w) // 2,
            win_y,
            w,
            h,
        )
        self.idx = -1
        self.tick = 0
        self.label = ""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._next)
        self.timer.start(300)
        self._next()

    def _next(self) -> None:
        self.tick += 1
        # 每 8 个 tick（2.4 秒）换一句；期间前 2 个 tick 留空，模拟字幕淡入
        if self.tick % 8 == 0:
            self.idx = (self.idx + 1) % len(LINES)
            self.label = LINES[self.idx]
        elif self.tick % 8 < 2:
            self.label = ""
        else:
            self.label = LINES[self.idx]
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0.0, QColor("#0F2027"))
        g.setColorAt(0.5, QColor("#203A43"))
        g.setColorAt(1.0, QColor("#2C5364"))
        p.fillRect(self.rect(), g)
        # 光斑装饰，模拟视频画面
        for cx, cy, r, col in (
            (w * 0.18, h * 0.30, 150, QColor(94, 234, 212, 36)),
            (w * 0.76, h * 0.22, 190, QColor(109, 139, 255, 44)),
            (w * 0.56, h * 0.80, 220, QColor(139, 92, 246, 30)),
            (w * 0.86, h * 0.72, 110, QColor(94, 234, 212, 24)),
        ):
            rg = QRadialGradient(QPointF(cx, cy), r)
            rg.setColorAt(0.0, col)
            rg.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(QRectF(cx - r, cy - r, r * 2, r * 2), rg)
        p.setPen(QColor(255, 255, 255, 64))
        p.setFont(QFont("Microsoft YaHei UI", 12))
        p.drawText(
            QRectF(2, 14, w - 4, 26),
            Qt.AlignmentFlag.AlignHCenter,
            "模拟视频画面 · 仅用于体验字幕翻译（tools/demo_video.py）",
        )
        # 字幕带
        if self.label:
            band = QRectF(24, self.sub_center_y - 42, w - 48, 84)
            p.setFont(QFont("Microsoft YaHei UI", 25, QFont.Weight.Bold))
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                p.setPen(QColor(0, 0, 0, 190))
                p.drawText(band.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, self.label)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(band, Qt.AlignmentFlag.AlignCenter, self.label)
        p.end()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = DemoVideo()
    win.show()
    sys.exit(app.exec())
