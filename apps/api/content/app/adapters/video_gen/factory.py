from __future__ import annotations

from app.adapters.video import get_video_provider
from app.adapters.video_gen.base import VideoGenProvider
from app.exceptions import AppError


def get_video_gen_provider(provider_code: str, credentials: dict) -> VideoGenProvider:
    if provider_code in {"chanjing", "google"}:
        provider = get_video_provider(provider_code, credentials)
        if not hasattr(provider, "submit_broll_clip") or not hasattr(provider, "poll_broll_clip"):
            raise AppError(
                "VIDEO_GEN_UNSUPPORTED",
                f"{provider_code!r} does not expose the video_gen contract",
                400,
            )
        return provider  # type: ignore[return-value]
    if provider_code == "seedance":
        raise AppError(
            "SEEDANCE_NOT_IMPLEMENTED",
            "Seedance registry is present but its adapter is not implemented yet.",
            501,
        )
    raise AppError("UNKNOWN_VIDEO_GEN_PROVIDER", f"Unknown video_gen provider: {provider_code!r}", 400)
