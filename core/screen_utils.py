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
