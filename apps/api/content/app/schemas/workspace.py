import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain.enums import WorkspaceType


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    workspace_type: WorkspaceType = WorkspaceType.GOODS
    default_locale: str = "zh-CN"
    supported_locales: list[str] | None = None
    brand_profile_json: dict[str, Any] | None = None
    tone_profile_json: dict[str, Any] | None = None
    compliance_profile_json: dict[str, Any] | None = None
    is_active: bool = True


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    workspace_type: WorkspaceType | None = None
    default_locale: str | None = None
    supported_locales: list[str] | None = None
    brand_profile_json: dict[str, Any] | None = None
    tone_profile_json: dict[str, Any] | None = None
    compliance_profile_json: dict[str, Any] | None = None
    is_active: bool | None = None


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    workspace_type: str
    default_locale: str
    supported_locales: list[str] | None = None
    brand_profile_json: dict[str, Any] | None = None
    tone_profile_json: dict[str, Any] | None = None
    compliance_profile_json: dict[str, Any] | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DomainGrantUpdate(BaseModel):
    """Sell or withdraw one domain for a Workspace.

    ``role_overrides`` maps a Content role to the DAM role it resolves to in this
    Workspace, so the operator can differentiate roles per Workspace.
    """

    enabled: bool
    role_overrides: dict[str, str] | None = None


class DomainGrantResponse(BaseModel):
    workspace_id: uuid.UUID
    domain: Literal["content", "dam"]
    enabled: bool
    role_overrides: dict[str, str]

    model_config = {"from_attributes": True}
