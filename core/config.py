"""应用配置：路径定位、加载/保存、取值校验。"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any


def app_root() -> Path:
    """源码运行时为项目根目录；打包成 exe 后为 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


ROOT = app_root()
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
CONFIG_PATH = DATA_DIR / "config.json"

ENGINES: dict[str, str] = {
    "local": "本地离线模型",
    "online": "在线翻译（必应主用 + MyMemory 备援）",
    "deepl": "DeepL API（需 Key）",
    "openai": "OpenAI 兼容接口（需 Key）",
}

DIRECTIONS: dict[str, tuple[str, str]] = {
    "zh2en": ("中", "英"),
    "en2zh": ("英", "中"),
    "auto": ("自动", "检测"),
}

LOCAL_MODEL_DIRS = {"zh2en": "opus-mt-zh-en", "en2zh": "opus-mt-en-zh"}


@dataclass
class AppConfig:
    engine: str = "local"
    direction: str = "zh2en"
    interval_ms: int = 180          # 抓屏采样间隔
    stable_ms: int = 320            # 新字幕需要持续稳定的时间
    disappear_ms: int = 1200        # 字幕消失多久判定一句结束
    min_score: float = 0.5          # OCR 置信度下限
    font_size: int = 16             # 译文字号(px)
    max_cards: int = 300            # 面板最多保留的台词条数
    panel_on_top: bool = True
    overlay_locked: bool = False
    overlay_rect: list[int] | None = None    # [x, y, w, h] 逻辑坐标
    panel_geometry: list[int] | None = None  # [x, y, w, h] 窗口整体几何
    deepl_key: str = ""
    openai_base: str = "https://api.openai.com/v1"
    openai_key: str = ""
    openai_model: str = "gpt-4o-mini"


def _clamp(val: Any, lo: int, hi: int, default: int) -> int:
    try:
        v = int(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def _clean_rect(val: Any) -> list[int] | None:
    if not isinstance(val, (list, tuple)) or len(val) != 4:
        return None
    try:
        x, y, w, h = (int(v) for v in val)
    except (TypeError, ValueError):
        return None
    if w <= 0 or h <= 0:
        return None
    return [x, y, w, h]


def local_model_status() -> dict[str, bool]:
    """检查两个离线翻译模型目录是否完整。"""
    status: dict[str, bool] = {}
    for key, dirname in LOCAL_MODEL_DIRS.items():
        d = MODELS_DIR / dirname
        ok = all(
            (d / name).is_file()
            for name in ("model.bin", "source.spm", "target.spm")
        )
        status[key] = ok
    return status


def load_config() -> AppConfig:
    cfg = AppConfig()
    if not CONFIG_PATH.is_file():
        return cfg
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    if not isinstance(raw, dict):
        return cfg
    known = {f.name for f in fields(AppConfig)}
    for k, v in raw.items():
        if k not in known or v is None:
            continue
        setattr(cfg, k, v)
    # 校验与规范化
    if cfg.engine not in ENGINES:
        cfg.engine = "local"
    if cfg.direction not in DIRECTIONS:
        cfg.direction = "zh2en"
    cfg.interval_ms = _clamp(cfg.interval_ms, 80, 600, 180)
    cfg.stable_ms = _clamp(cfg.stable_ms, 150, 1500, 320)
    cfg.disappear_ms = _clamp(cfg.disappear_ms, 600, 5000, 1200)
    cfg.font_size = _clamp(cfg.font_size, 13, 28, 16)
    cfg.max_cards = _clamp(cfg.max_cards, 30, 1000, 300)
    try:
        cfg.min_score = max(0.1, min(0.95, float(cfg.min_score)))
    except (TypeError, ValueError):
        cfg.min_score = 0.5
    cfg.panel_on_top = bool(cfg.panel_on_top)
    cfg.overlay_locked = bool(cfg.overlay_locked)
    cfg.overlay_rect = _clean_rect(cfg.overlay_rect)
    cfg.panel_geometry = _clean_rect(cfg.panel_geometry)
    for attr in ("deepl_key", "openai_base", "openai_key", "openai_model"):
        if not isinstance(getattr(cfg, attr), str):
            setattr(cfg, attr, getattr(AppConfig(), attr))
    return cfg


def save_config(cfg: AppConfig) -> bool:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_PATH.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp.replace(CONFIG_PATH)
        return True
    except OSError:
        return False
