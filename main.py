"""字幕同传 —— 实时视频字幕翻译（本机 OCR + 本地离线翻译模型）入口。"""
from __future__ import annotations

import os
import sys


def main() -> int:
    # 让 Qt 在高分屏上使用系统缩放，抓屏与窗口坐标保持一致（Qt 自己处理 DPR）
    os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from core.controller import AppController
    from ui import theme

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("字幕同传")
    app.setApplicationDisplayName("字幕同传")
    app.setOrganizationName("SubtitleTranslate")
    app.setWindowIcon(theme.app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(theme.app_qss())

    controller = AppController(app)
    controller.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
