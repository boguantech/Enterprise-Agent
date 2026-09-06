from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DeliveryPackage:
    stage: str
    title: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    image_urls: list[str] = field(default_factory=list)


@dataclass
class DeliveryResult:
    success: bool
    remote_id: str | None = None
    raw_response: Any = None
    normalized_error: str | None = None
    retryable: bool = True
    http_status: int | None = None


def split_text_chunks(text: str, *, limit: int) -> list[str]:
    normalized = str(text or "").replace("\r\n", "\n").strip()
    if not normalized:
        return []

    chunks: list[str] = []
    buffer = ""
    for unit in normalized.splitlines(keepends=True):
        if len(unit) > limit:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            rest = unit
            while len(rest) > limit:
                split_at = _best_split_index(rest, limit)
                chunks.append(rest[:split_at])
                rest = rest[split_at:]
            buffer = rest
            continue

        if len(buffer) + len(unit) <= limit:
            buffer += unit
            continue

        if buffer:
            chunks.append(buffer)
        buffer = unit

    if buffer:
        chunks.append(buffer)

    return [chunk for chunk in chunks if chunk]


def _best_split_index(text: str, limit: int) -> int:
    window = text[:limit]
    min_split = max(limit // 2, 1)
    for marker in ("\n", "。", "！", "？", ".", "!", "?", "；", ";", "，", ",", " "):
        idx = window.rfind(marker)
        if idx >= min_split:
            return idx + len(marker)
    return limit
