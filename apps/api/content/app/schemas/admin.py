from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


ContentRole = Literal["super_admin", "workspace_admin", "content_user"]


class AccountCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str
    workspace_id: str
    quota_policy_id: str | None = None
    content_role: ContentRole = "content_user"
    content_enabled: bool = True


class AccountUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workspace_id: str | None = None
    quota_policy_id: str | None = None
    is_active: bool | None = None
    content_role: ContentRole | None = None
    content_enabled: bool | None = None


class AccountResetPasswordRequest(BaseModel):
    password: str


class AccountResponse(BaseModel):
    id: str
    email: str
    is_active: bool
    content_role: ContentRole
    content_enabled: bool
    is_global_admin: bool
    dam_binding_status: Literal["unbound", "disabled", "unverified", "verified"]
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
    id: str
    provider_kind: str
    provider_code: str
    label: str
    display_name_internal: str | None
    has_credentials: bool
    credential_keys: list[str]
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
