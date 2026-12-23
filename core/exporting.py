"""台词记录的文本格式化（复制全部 / 导出 TXT），纯函数，便于测试。"""
from __future__ import annotations

import time


def direction_text(direction: str) -> str:
    return {"zh2en": "中 → 英", "en2zh": "英 → 中", "auto": "自动检测"}.get(
        direction, direction
    )


def _translation_text(card: dict) -> str:
    if card.get("status") == "done":
        return str(card.get("translation") or "")
    if card.get("status") == "pending":
        return "（翻译中）"
    return f"（翻译失败：{card.get('error') or '未知错误'}）"


def cards_to_clipboard(cards: list[dict]) -> str:
    blocks: list[str] = []
    for c in cards:
        blocks.append(f"[{c.get('time', '')}] {c.get('original', '')}\n{_translation_text(c)}")
    return "\n\n".join(blocks)


def cards_to_export(
    cards: list[dict],
    engine_label: str,
    direction: str,
    now: time.struct_time | None = None,
    title: str = "字幕同传 · 台词翻译记录",
) -> str:
    now = now or time.localtime()
    lines: list[str] = [
        title,
        f"导出时间：{time.strftime('%Y-%m-%d %H:%M:%S', now)}",
        f"翻译引擎：{engine_label}",
        f"语言方向：{direction_text(direction)}",
        f"共 {len(cards)} 条",
        "=" * 44,
    ]
    for i, c in enumerate(cards, start=1):
        lines.append(f"[{i:02d}] {c.get('time', '')}")
        lines.append("原文：" + str(c.get("original", "")).replace("\n", "\n      "))
        if c.get("status") == "done":
            lines.append("译文：" + str(c.get("translation", "")).replace("\n", "\n      "))
        elif c.get("status") == "pending":
            lines.append("译文：（未完成）")
        else:
            lines.append(f"译文：（翻译失败：{c.get('error') or '未知错误'}）")
        lines.append("-" * 44)
    return "\n".join(lines) + "\n"


def default_export_name(now: time.struct_time | None = None) -> str:
    now = now or time.localtime()
    return f"字幕翻译_{time.strftime('%Y%m%d_%H%M%S', now)}.txt"
