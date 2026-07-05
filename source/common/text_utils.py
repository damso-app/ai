from __future__ import annotations

import re
from collections.abc import Iterable


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def split_sentences(text: str | None) -> list[str]:
    normalized = normalize_text(text)
    if not normalized:
        return []

    parts = re.findall(r"[^.!?\n。！？]+[.!?。！？]?", normalized)
    sentences = [part.strip() for part in parts if part.strip()]
    return sentences or [normalized]


def shorten_text(text: str | None, max_chars: int, *, suffix: str = "...") -> str:
    normalized = normalize_text(text)
    if max_chars <= 0 or len(normalized) <= max_chars:
        return normalized
    if max_chars <= len(suffix):
        return normalized[:max_chars]
    return normalized[: max_chars - len(suffix)].rstrip() + suffix


def unique_preserve_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw_item in items:
        item = normalize_text(raw_item)
        if not item or item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def contains_any(text: str | None, keywords: Iterable[str]) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in keywords)


def format_duration_label(duration_ms: int | float | None) -> str:
    total_seconds = max(0, int((duration_ms or 0) / 1000))
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"
