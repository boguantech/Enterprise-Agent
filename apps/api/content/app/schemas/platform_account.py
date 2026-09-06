import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.publishing_executor import PublishMode, PublishPlatform

PlatformAccountAuthType = Literal["cookie", "api_token", "browser_profile", "manual"]
PlatformAccountTaskAction = Literal["login", "verify", "cleanup"]
PublicPlatformAccountPlatform = Literal["xiaohongshu", "wechat_official_account"]


class StrictPublicModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlatformAccountPermissions(BaseModel):
    allowed_modes: list[PublishMode] = Field(default_factory=lambda: ["draft"])
    can_read_metrics: bool = False
    remote_id_required: bool = True


class PlatformAccountCreate(StrictPublicModel):
    platform: PublicPlatformAccountPlatform
    account_name: str = Field(..., min_length=1, max_length=128)


class PlatformAccountUpdate(StrictPublicModel):
    account_name: str = Field(..., min_length=1, max_length=128)


class PlatformAccountResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    platform: PublishPlatform
    account_name: str
    platform_identity: str | None = None
    is_active: bool
    verification_status: Literal["unverified", "verified", "expired"]
    last_verified_at: datetime | None = None
    status_message: str | None = None
    legacy_read_only: bool = False
    created_at: datetime
    updated_at: datetime


class PlatformAccountTaskParams(BaseModel):
    schema_version: Literal["content.platform_account.task.v1"] = "content.platform_account.task.v1"
    workspace_id: uuid.UUID
    platform_account_id: uuid.UUID
    platform: PublishPlatform
    action: PlatformAccountTaskAction
    requested_by_user_id: uuid.UUID | None = None
    handoff_consumed_at: datetime | None = None
    browser_session: dict[str, str | int | float | None] | None = None


class PlatformAccountTaskResponse(BaseModel):
    task_run_id: uuid.UUID
    platform_account_id: uuid.UUID
    task_type: str
    task_status: str
    action: PlatformAccountTaskAction
    status_message: str | None = None
    last_verified_at: datetime | None = None
    handoff_url: str | None = None
    handoff_expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PlatformAccountLifecycleResponse(BaseModel):
    id: uuid.UUID
    is_active: bool
    cleanup_pending: bool = False
