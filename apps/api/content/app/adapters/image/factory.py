"""Factory for instantiating image providers from a (name, credentials, model) triple.

Mirrors ``app.adapters.video.factory.get_video_provider`` so the
service layer doesn't have to know the per-provider constructor shape.
The Protocol is in ``app.adapters.image.base.ImageProvider``.
"""

from __future__ import annotations

from app.adapters.image.base import ImageProvider
from app.adapters.image.chanjing_image import register as register_chanjing
from app.adapters.image.google_image import register as register_google
from app.adapters.image.gpt_image import register as register_openai
from app.adapters.image.registry import (
    build_image_provider,
    registered_image_provider_codes,
)
from app.adapters.image.async_image import register as register_async

register_openai()
register_async()
register_chanjing()
register_google()


def get_image_provider(
    provider: str,
    credentials: dict,
    *,
    model: str | None = None,
) -> ImageProvider:
    """Return a fresh adapter selected from the runtime registry."""
    return build_image_provider(provider, credentials, model=model)


def available_image_providers() -> tuple[str, ...]:
    """Return adapters currently registered by built-ins or deployment plugins."""
    return registered_image_provider_codes()
