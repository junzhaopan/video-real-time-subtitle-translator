"""字幕句子跟踪：把连续采样到的 OCR 文本变成一条条稳定的台词。

不依赖 Qt，可单独测试。核心规则：
- 同一段文字连续出现 >=2 帧且持续 >= stable_ms，才确认并输出新台词；
- 与当前台词相同 / 互为包含 / 高度相似，视为同一句（刷新存活时间，文本变长时发出 update）；
- 连续空帧达到 disappear_ms，判定当前台词消失（end）。
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from difflib import SequenceMatcher

_SPACE_RE = re.compile(r"\s+")
_CJK_SPACE_RE = re.compile(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])")
_NORM_STRIP_RE = re.compile(
    r"[\s\u3000，。！？、；：,.!?;:…—\-~～\"'“”‘’（）()\[\]【】《》<>·|_/\\]+"
)


def sanitize_lines(raw_lines) -> list[str]:
    """清理 OCR 行：去空白、合并 CJK 之间多余空格。"""
    out: list[str] = []
    for ln in raw_lines or []:
        s = _SPACE_RE.sub(" ", str(ln).replace("\u3000", " ")).strip()
        s = _CJK_SPACE_RE.sub("", s)
        if s:
            out.append(s)
    return out


def normalize(lines: list[str]) -> str:
    """比较用的归一化文本：去空白、标点、转小写。"""
    joined = "".join(lines).lower()
    return _NORM_STRIP_RE.sub("", joined)


def same_text(a: str, b: str) -> bool:
    """a、b 均为归一化文本。判断是否为同一句（含渐进显示/轻微抖动）。"""
    if a == b:
        return True
    if not a or not b:
        return False
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) >= 2 and short in long_:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) <= max(1, int(0.25 * max(la, lb))):
        return SequenceMatcher(None, a, b).ratio() >= 0.86
    return False


@dataclass
class TrackerEvent:
    kind: str                    # "new" | "update" | "end"
    item_id: int | None
    lines: list[str] = field(default_factory=list)


class SubtitleTracker:
    def __init__(self, stable_ms: int = 320, disappear_ms: int = 1200) -> None:
        self.stable_ms = int(stable_ms)
        self.disappear_ms = int(disappear_ms)
        self._next_id = 1
        self.active: dict | None = None
        self.candidate: dict | None = None

    def configure(self, stable_ms: int | None = None, disappear_ms: int | None = None) -> None:
        if stable_ms is not None:
            self.stable_ms = int(stable_ms)
        if disappear_ms is not None:
            self.disappear_ms = int(disappear_ms)

    def reset(self) -> None:
        """清空当前状态，但保持 id 单调递增（避免与已清除的卡片/在途翻译冲突）。"""
        self.active = None
        self.candidate = None

    def feed(self, raw_lines, ts: float | None = None) -> list[TrackerEvent]:
        ts = time.time() if ts is None else float(ts)
        events = self._feed(sanitize_lines(raw_lines), ts)
        # 无论有没有新事件，都顺带检查当前台词是否已超时消失
        if self.active and (ts - self.active["last_seen"]) * 1000.0 >= self.disappear_ms:
            events.append(TrackerEvent("end", self.active["id"], list(self.active["lines"])))
            self.active = None
        return events

    # ------------------------------------------------------------------
    def _feed(self, lines: list[str], ts: float) -> list[TrackerEvent]:
        events: list[TrackerEvent] = []
        norm = normalize(lines)

        if not norm:
            self.candidate = None
            return events

        active = self.active
        if active is not None:
            if norm == active["norm"]:
                active["last_seen"] = ts
                self.candidate = None
                return events
            if same_text(norm, active["norm"]):
                active["last_seen"] = ts
                self.candidate = None
                # 字幕逐渐显示完整：更新文本，稍后重新翻译
                if len(norm) > len(active["norm"]) and active["norm"] in norm:
                    active["lines"] = lines
                    active["norm"] = norm
                    events.append(TrackerEvent("update", active["id"], list(lines)))
                return events

        cand = self.candidate
        if cand is not None and (norm == cand["norm"] or same_text(norm, cand["norm"])):
            cand["count"] += 1
            if len(norm) > len(cand["norm"]):
                cand["lines"] = lines
                cand["norm"] = norm
        else:
            cand = {"lines": lines, "norm": norm, "since": ts, "count": 1}
            self.candidate = cand

        if cand["count"] >= 2 and (ts - cand["since"]) * 1000.0 >= self.stable_ms:
            if self.active is not None:
                events.append(
                    TrackerEvent("end", self.active["id"], list(self.active["lines"]))
                )
            item_id = self._next_id
            self._next_id += 1
            self.active = {
                "id": item_id,
                "lines": list(cand["lines"]),
                "norm": cand["norm"],
                "start": cand["since"],
                "last_seen": ts,
            }
            self.candidate = None
            events.append(TrackerEvent("new", item_id, list(cand["lines"])))
        return events
