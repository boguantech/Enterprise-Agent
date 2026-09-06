from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class TTSVoice:
    id: str
    name: str
    language: str | None = None
    sample_url: str | None = None
    extras: dict = field(default_factory=dict)


class TTSProvider(Protocol):
    provider_name: str

    async def list_voices(self, page: int = 1, page_size: int = 50) -> list[TTSVoice]:
        ...

    async def synthesize_speech(self, text: str, *, voice_id: str | None = None) -> str:
        ...
