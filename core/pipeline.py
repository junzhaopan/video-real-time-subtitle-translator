"""后台工作线程：OCR 识别线程 + 翻译线程。两者都通过 Qt 信号把结果发回主线程。"""
from __future__ import annotations

import copy
import queue
import threading
import time

from PySide6.QtCore import QThread, Signal


class RegionState:
    """选区区域（全局逻辑坐标 QRect 的整数元组），供主线程与工作线程共享。"""

    def __init__(self, rect: tuple[int, int, int, int] | None = None) -> None:
        self._lock = threading.Lock()
        self._rect = rect

    def set(self, rect: tuple[int, int, int, int] | None) -> None:
        with self._lock:
            self._rect = rect

    def get(self) -> tuple[int, int, int, int] | None:
        with self._lock:
            return self._rect


class OcrWorker(QThread):
    """常驻 OCR 线程：主线程把抓到的帧投递进来，这里识别并返回文本行。"""

    ready = Signal(str)
    failed = Signal(str)
    result = Signal(object)  # {"ts", "lines", "elapsed_ms"}

    def __init__(self, min_score: float = 0.5) -> None:
        super().__init__()
        self.min_score = min_score
        self._queue: "queue.Queue" = queue.Queue(maxsize=1)
        self._engine = None

    def submit(self, frame, ts: float) -> bool:
        try:
            self._queue.put_nowait({"frame": frame, "ts": ts})
            return True
        except queue.Full:
            return False

    def set_min_score(self, value: float) -> None:
        self.min_score = float(value)
        if self._engine is not None:
            self._engine.set_min_score(value)

    def stop(self) -> None:
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(None)
            except queue.Full:
                pass

    def run(self) -> None:
        from .ocr_engine import OcrEngine

        try:
            engine = OcrEngine(min_score=self.min_score)
            self._engine = engine
            engine.warmup()
        except Exception as exc:  # pragma: no cover - 环境问题
            self.failed.emit(f"OCR 引擎初始化失败：{type(exc).__name__}: {exc}")
            return
        self._engine.set_min_score(self.min_score)
        self.ready.emit("RapidOCR · 中英识别模型（本机）")

        while True:
            item = self._queue.get()
            if item is None:
                break
            t0 = time.perf_counter()
            try:
                lines = engine.recognize(item["frame"])
            except Exception:
                lines = []
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            self.result.emit(
                {
                    "ts": item["ts"],
                    "lines": lines,
                    "elapsed_ms": elapsed_ms,
                }
            )
        self._engine = None


class TranslateWorker(QThread):
    """常驻翻译线程：按队列顺序逐句翻译，绝不阻塞 OCR 与界面。"""

    done = Signal(int, int, int, str, str)  # job_id, item_id, ver, translation, provider_label
    failed = Signal(int, int, int, str)     # job_id, item_id, ver, error

    def __init__(self) -> None:
        super().__init__()
        self._queue: "queue.Queue" = queue.Queue()
        self._manager = None

    def submit(self, job: dict) -> None:
        self._queue.put(job)

    def stop(self) -> None:
        self._queue.put(None)

    def run(self) -> None:
        from .translator import TranslateError, TranslatorManager

        while True:
            job = self._queue.get()
            if job is None:
                break
            cfg = job.get("config")
            try:
                if self._manager is None:
                    self._manager = TranslatorManager(cfg)
                self._manager.config = copy.copy(cfg)
                text, label = self._manager.translate(job["text"], job["direction"])
                self.done.emit(
                    int(job["job_id"]),
                    int(job["item_id"]),
                    int(job["ver"]),
                    text,
                    label,
                )
            except TranslateError as exc:
                self.failed.emit(
                    int(job["job_id"]), int(job["item_id"]), int(job["ver"]), str(exc)
                )
            except Exception as exc:  # pragma: no cover
                self.failed.emit(
                    int(job["job_id"]),
                    int(job["item_id"]),
                    int(job["ver"]),
                    f"{type(exc).__name__}: {exc}",
                )
        if self._manager is not None:
            self._manager.close()
            self._manager = None
