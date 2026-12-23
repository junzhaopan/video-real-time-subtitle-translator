"""本地 OCR 引擎：RapidOCR（PP-OCRv4 中英识别模型，onnxruntime 本机推理）。

不联网、不上传任何图像。为字幕场景做了两项调整：
- 检测阶段限制最大边为 960（默认按短边放大到 736 会把字幕条放大数倍、白耗 CPU）；
- 把多行结果按纵向位置合并成行，按从上到下、从左到右排序。
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

_RE_CJK_SPACE = re.compile(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])")

_CONFIG_CACHE_PATH: Path | None = None


def _prepare_config(work_dir: Path | None = None) -> str:
    """基于 RapidOCR 自带配置生成适合字幕的配置文件，返回路径。"""
    global _CONFIG_CACHE_PATH
    import rapidocr_onnxruntime

    if work_dir is None:
        from .config import DATA_DIR

        work_dir = DATA_DIR
    work_dir.mkdir(parents=True, exist_ok=True)
    out = work_dir / "rapidocr_subtitle_config.yaml"

    pkg_dir = Path(rapidocr_onnxruntime.__file__).resolve().parent
    src = pkg_dir / "config.yaml"
    text = src.read_text(encoding="utf-8")

    # 1) 检测尺度：最大边 960，见模块说明
    text = text.replace("limit_side_len: 736", "limit_side_len: 960")
    text = text.replace("limit_type: min", "limit_type: max")
    text = text.replace("max_side_len: 2000", "max_side_len: 960")
    text = text.replace("min_side_len: 30", "min_side_len: 16")
    # 2) 模型路径改成绝对路径，避免工作目录不同导致找不到
    base = pkg_dir.as_posix()
    for name in (
        "ch_PP-OCRv4_det_infer.onnx",
        "ch_PP-OCRv4_rec_infer.onnx",
        "ch_ppocr_mobile_v2.0_cls_infer.onnx",
    ):
        text = text.replace(f"model_path: models/{name}", f"model_path: {base}/models/{name}")
    out.write_text(text, encoding="utf-8")
    _CONFIG_CACHE_PATH = out
    return str(out)


class OcrEngine:
    def __init__(self, min_score: float = 0.5, work_dir: Path | None = None) -> None:
        from rapidocr_onnxruntime import RapidOCR

        self.min_score = float(min_score)
        self._engine = RapidOCR(config_path=_prepare_config(work_dir))

    def warmup(self) -> None:
        """跑一次小图，让 onnxruntime 完成首次初始化。"""
        dummy = np.full((64, 256, 3), 255, dtype=np.uint8)
        try:
            self.recognize(dummy)
        except Exception:
            pass

    def set_min_score(self, value: float) -> None:
        self.min_score = float(value)

    def _preprocess(self, bgr: np.ndarray) -> np.ndarray:
        h, w = bgr.shape[:2]
        if h <= 0 or w <= 0:
            return bgr
        long_side = max(h, w)
        scale = 1.0
        if long_side < 560:
            scale = 720.0 / long_side
        if h * scale < 36:
            scale = min(4.0, 36.0 / max(h, 1))
        if long_side * scale > 1600:
            scale = 1600.0 / long_side
        if abs(scale - 1.0) > 0.05:
            import cv2

            new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
            interp = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
            bgr = cv2.resize(bgr, (new_w, new_h), interpolation=interp)
        return np.ascontiguousarray(bgr)

    def recognize(self, bgr: np.ndarray) -> list[str]:
        """识别一帧 BGR 图像，返回按阅读顺序排列的文本行。"""
        if bgr is None or bgr.size == 0:
            return []
        img = self._preprocess(bgr)
        try:
            result, _elapse = self._engine(img, use_cls=False)
        except TypeError:
            # 兼容不同版本的 RapidOCR 调用签名
            result, _elapse = self._engine(img)
        if not result:
            return []

        items: list[tuple[float, float, float, str]] = []
        for entry in result:
            try:
                box, txt, score = entry[0], entry[1], float(entry[2])
            except (IndexError, TypeError, ValueError):
                continue
            if score < self.min_score:
                continue
            txt = str(txt).strip()
            if not txt:
                continue
            xs = [float(p[0]) for p in box]
            ys = [float(p[1]) for p in box]
            items.append((min(ys), max(ys), min(xs), txt))
        if not items:
            return []

        items.sort(key=lambda t: (t[0], t[2]))
        lines: list[dict] = []
        for y0, y1, x, txt in items:
            placed = False
            for line in lines:
                overlap = min(y1, line["y1"]) - max(y0, line["y0"])
                min_h = max(1.0, min(y1 - y0, line["y1"] - line["y0"]))
                if overlap > 0.55 * min_h:
                    line["y0"] = min(line["y0"], y0)
                    line["y1"] = max(line["y1"], y1)
                    line["texts"].append((x, txt))
                    placed = True
                    break
            if not placed:
                lines.append({"y0": y0, "y1": y1, "texts": [(x, txt)]})
        lines.sort(key=lambda L: L["y0"])

        out: list[str] = []
        for line in lines:
            parts = [t for _, t in sorted(line["texts"], key=lambda p: p[0])]
            s = " ".join(parts)
            s = _RE_CJK_SPACE.sub("", s)
            s = re.sub(r"\s+", " ", s).strip()
            if s:
                out.append(s)
        return out
