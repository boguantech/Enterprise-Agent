from __future__ import annotations

from typing import Any, Protocol


class VideoGenProvider(Protocol):
    provider_name: str

    async def submit_broll_clip(self, *args: Any, **kwargs: Any) -> str:
        ...

    async def poll_broll_clip(self, task_id: str) -> dict:
        ...
