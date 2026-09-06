from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ProviderName = str
AspectRatio = Literal["portrait", "landscape", "square"]


# ── Defaults ────────────────────────────────────────────────────────


class MediaProviderDefaults(BaseModel):
    """User-selected defaults for video generation. All optional."""

    avatar_id: str | None = None
    voice_id: str | None = None
    aspect_ratio: AspectRatio | None = "portrait"


# ── CRUD payloads ───────────────────────────────────────────────────


class MediaProviderConfigCreate(BaseModel):
    provider: ProviderName = Field(..., min_length=1, max_length=64)
    label: str = Field(..., min_length=1, max_length=255)
    # Provider-specific keys: chanjing → {app_id, secret_key}; jogg → {api_key}
    credentials: dict[str, str]
    defaults: MediaProviderDefaults = MediaProviderDefaults()


class MediaProviderConfigUpdate(BaseModel):
    label: str | None = Field(None, min_length=1, max_length=255)
    credentials: dict[str, str] | None = None
    defaults: MediaProviderDefaults | None = None


class MediaProviderConfigResponse(BaseModel):
    """Safe response shape for provider configs.

    `provider` is `str` not `Literal` on purpose: the DB is the source of truth
    and may contain legacy/future provider names the current code doesn't know
    about. Reads must be permissive. Writes (Create/Validate) still use the
    Literal — that's where we enforce the enum.

    Credentials are write-only over HTTP. The response only exposes which
    fields are configured so edit forms can prompt for replacement.
    """

    id: str
    provider: str
    provider_code: str | None = None
    provider_kind: str | None = None
    display_name_internal: str | None = None
    label: str
    has_credentials: bool
    credential_keys: list[str]
    defaults: MediaProviderDefaults
    is_active: bool

    model_config = {"from_attributes": True}


class MediaProviderValidateRequest(BaseModel):
    """Validate raw credentials before saving (no DB write)."""

    provider: ProviderName = Field(..., min_length=1, max_length=64)
    credentials: dict[str, str]


# ── Avatar / Voice listing (proxied to provider) ────────────────────


class AvatarItem(BaseModel):
    id: str
    name: str
    gender: str | None = None  # normalized: "male" | "female" | None
    age: str | None = None      # normalized: "young" | "adult" | "senior" | None
    preview_image_url: str
    preview_video_url: str | None = None
    # Provider-specific hints (e.g. Chanjing figure_type, paired_voice_id) that
    # the frontend should echo back via VideoGenerateRequest.provider_extras at
    # create time.
    extras: dict = {}


class VoiceItem(BaseModel):
    id: str
    name: str
    gender: str | None = None  # normalized
    age: str | None = None      # normalized
    language: str | None = None
    sample_url: str
    # Mirror of AvatarItem.extras — primarily carries `tag_ids` so the
    # picker's chip-filter logic is identical for avatars and voices.
    extras: dict = {}


class VoicePreviewRequest(BaseModel):
    """POST /api/v1/media-providers/{id}/voices/{voice_id}/preview body."""

    text: str = Field(..., min_length=1, max_length=4000)


class VoicePreviewResponse(BaseModel):
    audio_url: str


# ── Tag dictionary (provider-side filter chips) ─────────────────────


class TagOption(BaseModel):
    """One filterable tag — id matches values in AvatarItem.extras.tag_ids
    so the picker can render a chip and the frontend joins by id."""

    id: str
    name: str
    parent_id: str | None = None  # None = root-level chip


class TagCategory(BaseModel):
    """A category groups related tags (e.g. "场景" → 商务/户外/厨房).

    Empty `tags` is allowed — a provider may publish a category before
    populating it. Providers without a tag taxonomy return `[]`.
    """

    id: str
    name: str
    tags: list[TagOption] = []
