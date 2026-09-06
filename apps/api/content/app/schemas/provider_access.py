from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProviderAuthorizationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_kind: str = Field(pattern="^(llm|media)$")
    provider_config_id: uuid.UUID
    workspace_id: uuid.UUID
    capability_scope: list[str] = Field(default_factory=list)
    reason: str | None = Field(None, max_length=600)


class ProviderAuthorizationResponse(BaseModel):
    id: uuid.UUID
    provider_kind: str
    provider_config_id: uuid.UUID
    workspace_id: uuid.UUID
    capability_scope: list[str] | None
    is_active: bool
    revoked_at: datetime | None
    reason: str | None

    model_config = ConfigDict(from_attributes=True)


class ProviderAuthorizationRevoke(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(None, max_length=600)
