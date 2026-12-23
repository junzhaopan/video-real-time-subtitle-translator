"""屏幕像素转换工具（与界面解耦，便于测试）。"""
from __future__ import annotations

import numpy as np
from PySide6.QtGui import QImage


def qimage_to_bgr(img: QImage) -> np.ndarray:
    """把 QImage 转成独立内存的 BGR ndarray。

    注意必须显式 copy()：当 bytesPerLine == width*3（宽度是 4 的倍数）时，
    切片后的数组本身就是 C 连续视图，ascontiguousarray 不会复制，返回的数组会
    继续引用 QImage 内部缓冲区；QImage 释放后 OCR 线程就会读到无效数据。
    """
    if img.format() != QImage.Format.Format_BGR888:
        img = img.convertToFormat(QImage.Format.Format_BGR888)
    w, h = img.width(), img.height()
    if w <= 0 or h <= 0:
        raise ValueError("empty QImage")
    bpl = img.bytesPerLine()
    arr = np.frombuffer(img.constBits(), dtype=np.uint8, count=bpl * h)
    arr = arr.reshape(h, bpl)[:, : w * 3].reshape(h, w, 3)
    out = arr.copy()
    return out


def grab_screen_rect(screen, rect) -> np.ndarray | None:
    """从指定屏幕抓取虚拟桌面逻辑矩形 rect，返回独立内存的 BGR ndarray。

    关键：QScreen.grabWindow(0, x, y, w, h) 的 x/y 是【相对该屏幕左上角】的
    逻辑坐标，不是虚拟桌面的全局坐标。主屏原点为 (0, 0) 时两者相同，单屏下
    看不出问题；但在非主屏（例如位于主屏下方的副屏、混合 DPI 屏幕）上传全局
    坐标会抓到全黑图像，导致 OCR 永远识别不到文字。
    """
    sg = screen.geometry()
    inter = rect.intersected(sg)
    if inter.width() < 8 or inter.height() < 8:
        return None
    pixmap = screen.grabWindow(
        0,
        inter.x() - sg.x(),
        inter.y() - sg.y(),
        inter.width(),
        inter.height(),
    )
    if pixmap.isNull():
        return None
    img = pixmap.toImage()
    if img.width() <= 0 or img.height() <= 0:
        return None
    return qimage_to_bgr(img)
