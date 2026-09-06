from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderDefinition:
    code: str
    kinds: tuple[str, ...]
    required_credentials: tuple[str, ...]
    display_name_internal: str
    supports_remote_validation: bool = True


PROVIDER_DEFINITIONS: dict[str, ProviderDefinition] = {
    "openai_image": ProviderDefinition(
        code="openai_image",
        kinds=("image",),
        required_credentials=("api_key", "base_url"),
        display_name_internal="OpenAI-Compatible Image",
    ),
    "async_image": ProviderDefinition(
        code="async_image",
        kinds=("image",),
        required_credentials=("api_key", "base_url"),
        display_name_internal="Async Image Provider",
        # The adapter uses the provider-specific async submit/poll contract;
        # it has no generic credentials probe to call before a real ImageJob.
        supports_remote_validation=False,
    ),
    "google": ProviderDefinition(
        code="google",
        kinds=("image", "video_gen"),
        required_credentials=("api_key",),
        display_name_internal="Google Media",
    ),
    "chanjing": ProviderDefinition(
        code="chanjing",
        kinds=("image", "video_gen", "tts", "avatar_video"),
        required_credentials=("app_id", "secret_key"),
        display_name_internal="Chanjing",
    ),
    "jogg": ProviderDefinition(
        code="jogg",
        kinds=("tts", "avatar_video"),
        required_credentials=("api_key",),
        display_name_internal="Jogg",
    ),
    "custom_tts": ProviderDefinition(
        code="custom_tts",
        kinds=("tts",),
        required_credentials=("api_key", "base_url"),
        display_name_internal="Custom TTS",
    ),
    "seedance": ProviderDefinition(
        code="seedance",
        kinds=("video_gen",),
        required_credentials=("api_key", "base_url"),
        display_name_internal="Seedance",
        supports_remote_validation=False,
    ),
}


def get_provider_definition(provider_code: str) -> ProviderDefinition:
    try:
        return PROVIDER_DEFINITIONS[provider_code]
    except KeyError as exc:
        # Image adapters are deployment plugins. Their codes are intentionally
        # absent from this domain catalog; the runtime registry is authoritative.
        try:
            from app.adapters.image.factory import available_image_providers

            if provider_code in available_image_providers():
                return ProviderDefinition(
                    code=provider_code,
                    kinds=("image",),
                    required_credentials=("api_key", "base_url"),
                    display_name_internal=provider_code,
                    supports_remote_validation=False,
                )
        except Exception:
            pass
        raise ValueError(f"Unknown provider_code: {provider_code}") from exc


def infer_provider_kind(provider_code: str, current_kind: str | None = None) -> str | None:
    if current_kind:
        return current_kind
    try:
        definition = get_provider_definition(provider_code)
    except ValueError:
        definition = None
    if not definition:
        return None
    if "avatar_video" in definition.kinds:
        return "avatar_video"
    return definition.kinds[0] if definition.kinds else None


CAPABILITY_BUSINESS_META: dict[str, dict[str, str]] = {
    "image_gen": {
        "label": "高清生图",
        "icon": "🖼️",
        "description": "用于封面图、营销配图、商品主视觉生成",
    },
    "video_gen": {
        "label": "品牌短视频",
        "icon": "🎬",
        "description": "用于 B-roll、文生视频、图生视频",
    },
    "tts": {
        "label": "语音合成",
        "icon": "🔊",
        "description": "用于文本转语音与音频预览",
    },
    "avatar_video": {
        "label": "数字人口播",
        "icon": "👤",
        "description": "兼容型数字人口播能力，按需启用",
    },
}
