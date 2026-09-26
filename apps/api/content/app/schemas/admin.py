from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


ContentRole = Literal["none", "super_admin", "workspace_admin", "content_user"]
DAMRole = Literal[
    "dam_admin", "dam_operator", "dam_editor", "dam_copywriter", "dam_downloader"
]


class AccountCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str
    workspace_id: str
    access: Literal["content", "dam", "both"] = "content"
    quota_policy_id: str | None = None
    content_role: ContentRole = "content_user"
    # Required for access="dam" (no Content role exists to derive from),
    # optional for access="both" where it overrides the default mapping.
    dam_role: DAMRole | None = None

    @model_validator(mode="after")
    def _require_dam_role_for_dam_access(self) -> "AccountCreateRequest":
        if self.access == "dam" and self.dam_role is None:
            raise ValueError("dam_role is required when access is 'dam'")
        return self


class AccountUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workspace_id: str | None = None
    quota_policy_id: str | None = None
    is_active: bool | None = None
    content_role: ContentRole | None = None


class AccountResetPasswordRequest(BaseModel):
    password: str


class AccountResponse(BaseModel):
    id: str
    email: str
    is_active: bool
    content_role: ContentRole
    access: Literal["content", "dam", "both"]
    is_global_admin: bool
    dam_binding_status: Literal["unbound", "disabled", "unverified", "verified"]
    # Concrete DAM role from ``dam.workspace_members``; ``None`` when the account
    # has no DAM projection (pure Content). Lets the account list show the same
    # role the server projected instead of only the binding status.
    dam_role: DAMRole | None = None
    workspace_id: str | None
    quota_policy_id: str | None


class QuotaPolicyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    daily_image_requests: int | None = Field(None, ge=0)
    daily_video_requests: int | None = Field(None, ge=0)
    daily_tts_characters: int | None = Field(None, ge=0)
    max_concurrent_jobs: int | None = Field(None, ge=0)
    is_active: bool = True


class QuotaPolicyUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    daily_image_requests: int | None = Field(None, ge=0)
    daily_video_requests: int | None = Field(None, ge=0)
    daily_tts_characters: int | None = Field(None, ge=0)
    max_concurrent_jobs: int | None = Field(None, ge=0)
    is_active: bool | None = None


class QuotaPolicyResponse(QuotaPolicyCreate):
    id: str

    model_config = {"from_attributes": True}


class ProviderConfigAdminCreate(BaseModel):
    provider_kind: str
    provider_code: str
    label: str = Field(..., min_length=1, max_length=255)
    display_name_internal: str | None = None
    credentials: dict[str, str]
    defaults: dict = Field(default_factory=dict)
    is_active: bool = True


class ProviderConfigAdminUpdate(BaseModel):
    provider_kind: str | None = None
    provider_code: str | None = None
    label: str | None = Field(None, min_length=1, max_length=255)
    display_name_internal: str | None = None
    credentials: dict[str, str] | None = None
    defaults: dict | None = None
    is_active: bool | None = None
    is_internal_only: bool | None = None


class ProviderConfigAdminResponse(BaseModel):
    """Provider config as shown on the governance surface.

    Deliberately carries no ``credential_keys``: the credential **key names**
    (``api_key``/``base_url``) are an implementation detail and must not be
    sent to a client that can read the endpoint. Only ``has_credentials`` tells
    an operator whether the provider is configured.
    """

    id: str
    provider_kind: str
    provider_code: str
    label: str
    display_name_internal: str | None
    has_credentials: bool
    defaults: dict
    is_active: bool
    is_internal_only: bool


class CapabilityPresetCreate(BaseModel):
    capability: str
    preset_name: str = Field(..., min_length=1, max_length=120)
    provider_config_id: str | None = None
    quota_policy_id: str | None = None
    model_code: str | None = None
    voice_id: str | None = None
    is_default: bool = False
    is_active: bool = True


class CapabilityPresetUpdate(BaseModel):
    preset_name: str | None = Field(None, min_length=1, max_length=120)
    provider_config_id: str | None = None
    quota_policy_id: str | None = None
    model_code: str | None = None
    voice_id: str | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class CapabilityPresetResponse(BaseModel):
    id: str
    capability: str
    preset_name: str
    provider_config_id: str | None
    quota_policy_id: str | None
    model_code: str | None
    voice_id: str | None
    is_default: bool
    is_active: bool


class UsageEventResponse(BaseModel):
    id: str
    account_id: str | None
    workspace_id: str | None
    capability: str
    preset_id: str | None
    provider_code: str | None
    model_code: str | None
    request_units: int
    output_units: int
    status: str
    error_code: str | None
    object_type: str | None
    object_id: str | None
    usage_ref: str | None
    detail_json: dict | None
    error_message: str | None
    created_at: str


class ContentAuditRecordResponse(BaseModel):
    id: str
    account_id: str | None
    workspace_id: str | None
    capability: str | None
    object_type: str
    object_id: str | None
    status: str
    request_summary: str | None
    output_summary: str | None
    moderation_flags: dict | None
    operator_notes: str | None
    created_at: str
