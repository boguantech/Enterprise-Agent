from __future__ import annotations

import base64
import logging

import httpx

from app.adapters.tts.base import TTSVoice
from app.exceptions import AppError

logger = logging.getLogger(__name__)


class OpenAICompatibleTTSProvider:
    provider_name = "custom_tts"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str | None = None,
        voice: str | None = None,
        output_format: str | None = None,
    ):
        self.api_key = api_key or ""
        self.base_url = (base_url or "").rstrip("/")
        # The model id belongs to the deployment's provider config; nothing is
        # defaulted in code, and an unconfigured provider fails explicitly.
        self.model = (model or "").strip()
        self.voice = voice or "alloy"
        self.output_format = output_format or "mp3"

    async def list_voices(self, page: int = 1, page_size: int = 50) -> list[TTSVoice]:
        # Generic OpenAI-compatible TTS providers usually do not expose a
        # reliable voice catalog endpoint. Keep this explicit instead of
        # guessing from undocumented routes.
        return []

    async def synthesize_speech(self, text: str, *, voice_id: str | None = None) -> str:
        if not self.api_key or not self.base_url or not self.model:
            raise AppError(
                "TTS_NOT_CONFIGURED",
                "Custom TTS provider is not configured (api key, base url and model are required)",
                400,
            )
        url = f"{self.base_url}/audio/speech"
        payload = {
            "model": self.model,
            "voice": voice_id or self.voice,
            "input": text,
            "format": self.output_format,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise AppError(
                "CUSTOM_TTS_FAILED",
                f"Custom TTS returned {resp.status_code}: {resp.text[:240]}",
                502,
            )
        b64 = base64.b64encode(resp.content).decode("ascii")
        mime = {
            "mp3": "audio/mpeg",
            "wav": "audio/wav",
            "flac": "audio/flac",
        }.get(self.output_format.lower(), "audio/mpeg")
        return f"data:{mime};base64,{b64}"
