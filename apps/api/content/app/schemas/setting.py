from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.prediction import (
    PREDICTION_PROFILE_DEFAULT,
    PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE as PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE,
    PREDICTION_PROVIDER_UNAVAILABLE_ERROR_CODE as PREDICTION_PROVIDER_UNAVAILABLE_ERROR_CODE,
    PredictionProfile,
)

# Each label is (zh, en); callers use _pick(lang, label_tuple).
MODEL_TYPE_LABELS: dict[str, tuple[str, str]] = {
    "text_llm":   ("文本 LLM",   "Text LLM"),
    "vision_llm": ("视觉 LLM",   "Vision LLM"),
    "video_gen":  ("视频生成",   "Video Generation"),
    "image_gen":  ("图像生成",   "Image Generation"),
    "tts":        ("语音合成",   "Voice Synthesis"),
    "embedding":  ("向量模型",   "Embedding"),
}

# System-level scenes (not tied to any app). label is (zh, en).
# ``asset_tagging`` is intentionally NOT here — it's registered as an
# app (see app/apps/definitions/asset_tagging.md), and including it in
# both places produced duplicate SceneSection entries with the same
# scene_key in the API response (Alpine x-for duplicate-key warning).
SYSTEM_SCENES: dict[str, dict] = {
    "knowledge":        {"label": ("知识库建设",   "Knowledge Base"),     "icon": "📚", "model_types": ["text_llm"]},
    "brandkit_extract": {"label": ("品牌规范提取", "Brand Kit Extraction"), "icon": "🎨", "model_types": ["text_llm"]},
    "oransim_prediction": {"label": ("策略仿真推演", "Strategy Simulation"), "icon": "📈", "model_types": ["text_llm"]},
    "assistant":         {"label": ("AI 助手", "AI Assistant"), "icon": "🤖", "model_types": ["text_llm"]},
}


def pick_label(label: str | tuple[str, str], language: str) -> str:
    """Return zh or en variant from a tuple; pass strings through unchanged."""
    if isinstance(label, tuple):
        return label[1] if (language or "").lower().startswith("en") else label[0]
    return label


class ModelTypeConfig(BaseModel):
    model_type: str
    model_type_label: str
    config_id: str | None
    config_label: str | None
    model_name: str | None = None  # scene-level override (NULL → use config's default model)


class SceneSection(BaseModel):
    scene_key: str
    label: str
    icon: str
    scene_type: str  # "system" | "app"
    model_configs: list[ModelTypeConfig]


class LLMSceneConfigsResponse(BaseModel):
    sections: list[SceneSection]


class SceneConfigUpdate(BaseModel):
    scene_key: str
    model_type: str
    config_id: str | None = None
    model_name: str | None = None


class LLMSceneConfigsUpdate(BaseModel):
    updates: list[SceneConfigUpdate]


class EndpointModelsResponse(BaseModel):
    models: list[str]


# ── Media capability defaults (image / video / TTS) ────────────────

class MediaCapabilityOption(BaseModel):
    """A selectable (provider + model/voice) combo for a capability dropdown.

    ``available=False`` means the provider behind this option isn't configured
    yet (no API key on file). UIs should still surface it — disabled — so
    users see what *could* be available; selection is blocked until they
    set up the credential."""
    provider_config_id: str   # empty string when ``available`` is False
    provider: str             # chanjing | jogg | google
    provider_label: str
    model_code: str | None    # for image_gen / video_gen
    voice_id: str | None      # for tts
    display_label: str        # "🎬 蝉镜 · Doubao-Seedance-1.0-pro"
    available: bool = True

    # Reference-image capabilities (video_gen only). Each axis is independent:
    # ``first_frame`` = hard constraint, video starts from this image (i2v).
    # ``style_references`` = soft guidance, model "looks at" these images.
    # Default False — frontend hides the matched-asset chip when the active
    # model can't actually consume the corresponding reference channel.
    # Adding new axes (last_frame, identity_reference) is just one more
    # bool field with default=False — non-breaking for existing options.
    supports_first_frame: bool = False
    supports_style_references: bool = False
    # Aspect-ratio constraints for the first_frame channel (only meaningful
    # when ``supports_first_frame`` is True). Different vision-to-video
    # providers reject inputs outside their accepted aspect window:
    # chanjing/Doubao-Seedance returns code=50000 for anything outside
    # [0.5, 2.0]; veo's API is more forgiving but extremely tall/wide
    # images still degrade. We surface the window so the picker can
    # disable out-of-range thumbnails BEFORE submit, instead of users
    # discovering the limit via a strict-gate failure mid-generation.
    # ``None`` means the provider has no documented hard limit — no
    # client-side filtering applied.
    first_frame_aspect_min: float | None = None
    first_frame_aspect_max: float | None = None


class MediaCapabilityConfig(BaseModel):
    capability: str          # image_gen | video_gen | tts
    label: str
    icon: str
    description: str
    current_provider_config_id: str | None
    current_model_code: str | None
    current_voice_id: str | None
    options: list[MediaCapabilityOption]


class MediaCapabilitiesResponse(BaseModel):
    capabilities: list[MediaCapabilityConfig]


class MediaCapabilityUpdate(BaseModel):
    capability: str
    provider_config_id: str | None = None
    model_code: str | None = None
    voice_id: str | None = None


class MediaCapabilitiesUpdateRequest(BaseModel):
    updates: list[MediaCapabilityUpdate]


class LLMConfigCreate(BaseModel):
    label: str
    provider: str  # openai | minimax | custom
    api_key: str
    base_url: str
    model_name: str
    is_approved: bool = False


class LLMConfigUpdate(BaseModel):
    label: str | None = None
    provider: str | None = None
    api_key: str | None = None
    base_url: str | None = None
    model_name: str | None = None
    is_approved: bool | None = None


class LLMConfigResponse(BaseModel):
    """Safe LLM config projection.

    API keys are write-only over HTTP. Operators can replace a key, but list
    and detail responses expose only whether one exists plus a short preview.
    """

    id: str
    label: str
    provider: str
    has_key: bool
    base_url: str
    model_name: str
    is_active: bool
    is_approved: bool

    model_config = {"from_attributes": True}


class LLMValidateRequest(BaseModel):
    api_key: str
    base_url: str
    model_name: str
    provider: str = "custom"


class LLMFetchModelsRequest(BaseModel):
    api_key: str
    base_url: str
    provider: str  # openai | minimax | anthropic | deepseek | kimi | grok | custom


class LLMFetchModelsResponse(BaseModel):
    models: list[str]
    recommended: str


# ── MCP Token ────────────────────────────────────────────────────

# ── Prediction settings (business contract) ───────────────────────

PREDICTION_SETTINGS_DEFAULTS = {
    "persona_ai_enabled": False,
    "prediction_profile": PREDICTION_PROFILE_DEFAULT.value,
}


class PredictionSettingsValues(BaseModel):
    persona_ai_enabled: bool = False
    prediction_profile: PredictionProfile = PREDICTION_PROFILE_DEFAULT
    provider_config_id: str | None = None
    provider_model: str | None = None


class PredictionSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    persona_ai_enabled: bool | None = None
    prediction_profile: str | None = None
    provider_config_id: str | None = None
    provider_model: str | None = None


class PredictionProviderMetadata(BaseModel):
    """Safe effective Provider identity; credentials and endpoints are omitted."""

    config_id: str
    provider: str
    model: str
    source: Literal[
        "workspace_override",
        "global_scene_default",
        "active_global_policy",
    ]


class PredictionSettingsResponse(PredictionSettingsValues):
    effective: PredictionSettingsValues
    source: Literal["workspace_override", "global_default"]
    override: PredictionSettingsUpdate | None = None
    effective_provider: PredictionProviderMetadata | None = None


# Public Settings product contract. Provider governance remains an internal
# service concern owned by the Provider change and is deliberately absent from
# the global-default/Workspace-override DTO.
class PredictionBusinessSettingsValues(BaseModel):
    persona_ai_enabled: bool = False
    prediction_profile: PredictionProfile = PREDICTION_PROFILE_DEFAULT


class PredictionBusinessSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    persona_ai_enabled: bool | None = None
    prediction_profile: str | None = None


class PredictionBusinessSettingsResponse(PredictionBusinessSettingsValues):
    effective: PredictionBusinessSettingsValues
    source: Literal["workspace_override", "global_default"]
    override: PredictionBusinessSettingsUpdate | None = None


# ── Oransim Settings (migration-only compatibility projection) ─────

ORANSIM_DEFAULT_CONFIG: dict = {
    "llm_mode": "api",
    "soul_pool_size": 100,
    "lifecycle_days": 14,
    "pop_size": 10000,
    "llm_config_id": None,
    "use_real_kol": False,
    "use_llm_per_workspace": {},
}


class OransimConfigResponse(BaseModel):
    llm_mode: str = "api"                     # mock | api
    soul_pool_size: int = 100
    lifecycle_days: int = 14
    pop_size: int = 10000
    llm_config_id: str | None = None
    use_real_kol: bool = False
    use_llm_per_workspace: dict[str, bool] = {}


class OransimConfigUpdate(BaseModel):
    llm_mode: str | None = None
    soul_pool_size: int | None = None
    lifecycle_days: int | None = None
    pop_size: int | None = None
    llm_config_id: str | None = None
    use_real_kol: bool | None = None
    use_llm_per_workspace: dict[str, bool] | None = None


class OransimEnvResponse(BaseModel):
    """Safe Oransim projection; ``LLM_API_KEY`` is a status, never a secret."""
    LLM_MODE: str = "api"
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = "未配置"
    LLM_MODEL: str = ""
    SOUL_POOL_N: int = 100
    POP_SIZE: int = 10000


class McpTokenCreate(BaseModel):
    label: str
    workspace_id: uuid.UUID
    tool_profiles: list[str] = Field(default_factory=lambda: ["read"])
    expires_at: datetime | None = None


class McpTokenResponse(BaseModel):
    id: str
    label: str
    token_preview: str  # "••••xxxx"
    created_at: str
    last_used_at: str | None = None  # null = never used
    workspace_id: uuid.UUID | None = None
    tool_profiles: list[str] = Field(default_factory=list)
    is_active: bool = False
    expires_at: datetime | None = None

    model_config = {"from_attributes": True}


class McpTokenCreatedResponse(McpTokenResponse):
    raw_token: str  # shown only once
