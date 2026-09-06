from __future__ import annotations

from app.adapters.tts.base import TTSProvider, TTSVoice
from app.adapters.tts.openai_compatible import OpenAICompatibleTTSProvider
from app.adapters.video import get_video_provider
from app.exceptions import AppError


class _VideoWrappedTTSProvider:
    def __init__(self, provider_name: str, credentials: dict):
        self.provider_name = provider_name
        self._video_provider = get_video_provider(provider_name, credentials)

    async def list_voices(self, page: int = 1, page_size: int = 50) -> list[TTSVoice]:
        voices = await self._video_provider.list_voices(page=page, page_size=page_size)
        return [
            TTSVoice(
                id=v.id,
                name=v.name,
                language=v.language,
                sample_url=v.sample_url,
                extras=v.extras or {},
            )
            for v in voices
        ]

    async def synthesize_speech(self, text: str, *, voice_id: str | None = None) -> str:
        if not voice_id:
            raise AppError("VOICE_ID_REQUIRED", "voice_id is required for this TTS provider", 400)
        return await self._video_provider.synthesize_speech(voice_id, text)


def get_tts_provider(provider_code: str, credentials: dict, *, defaults: dict | None = None) -> TTSProvider:
    defaults = defaults or {}
    if provider_code in {"chanjing", "jogg"}:
        return _VideoWrappedTTSProvider(provider_code, credentials)
    if provider_code == "custom_tts":
        return OpenAICompatibleTTSProvider(
            api_key=credentials.get("api_key", ""),
            base_url=credentials.get("base_url", ""),
            model=credentials.get("model") or defaults.get("model"),
            voice=credentials.get("voice") or defaults.get("voice_id"),
            output_format=credentials.get("output_format") or defaults.get("output_format"),
        )
    raise AppError("UNKNOWN_TTS_PROVIDER", f"Unknown TTS provider: {provider_code!r}", 400)
