from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


AssistantThreadStatus = Literal["active", "archived"]
AssistantMessageRole = Literal["user", "assistant", "tool", "system"]
AssistantMemoryStatus = Literal["candidate", "accepted", "rejected"]


class AssistantThreadCreate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    workspace_id: uuid.UUID | None = None
    focus_offer_id: uuid.UUID | None = None
    role_id: str | None = Field(None, min_length=1, max_length=64)


class AssistantThreadUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    focus_offer_id: uuid.UUID | None = None
    role_id: str | None = Field(None, min_length=1, max_length=64)
    status: AssistantThreadStatus | None = None


class AssistantThreadResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    focus_offer_id: uuid.UUID | None = None
    role_id: str
    title: str
    status: AssistantThreadStatus
    channel: str
    context_summary: str | None = None
    context_window_tokens: int
    last_message_at: datetime | None = None
    last_message_preview: str | None = None
    created_by_user_id: uuid.UUID | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AssistantMessageResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    thread_id: uuid.UUID
    sequence: int
    role: AssistantMessageRole
    content: str
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("metadata_json", mode="before")
    @classmethod
    def project_browser_safe_metadata(cls, value: Any) -> dict[str, Any] | None:
        if not isinstance(value, dict):
            return None
        projected: dict[str, Any] = {}
        actions = value.get("pending_actions")
        if isinstance(actions, list):
            safe_actions: list[dict[str, Any]] = []
            for item in actions:
                if not isinstance(item, dict):
                    continue
                safe: dict[str, Any] = {
                    key: item.get(key)
                    for key in ("id", "tool_name", "summary", "status")
                    if item.get(key) is not None
                }
                if isinstance(item.get("result"), dict):
                    safe["result"] = _safe_action_result(item["result"])
                if item.get("error"):
                    safe["error"] = str(item["error"])[:240]
                safe_actions.append(safe)
            projected["pending_actions"] = safe_actions
        return projected or None


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    workspace_id: uuid.UUID | None = None
    focus_offer_id: uuid.UUID | None = None
    role_id: str | None = Field(None, min_length=1, max_length=64)
    config_id: str | None = None
    model_override: str | None = None


class AssistantRoleResponse(BaseModel):
    id: str
    name_zh: str
    name_en: str
    emoji: str
    description_zh: str
    description_en: str


class AssistantMemoryResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    scope_type: Literal["workspace", "offer"] = "workspace"
    scope_id: uuid.UUID | None = None
    surface: Literal["all", "assistant", "topic", "article", "image", "script"] = "assistant"
    memory_type: Literal["rule", "preference", "prohibition"] = "preference"
    is_active: bool = False
    content: str
    status: AssistantMemoryStatus
    confidence: float | None = None
    source: str
    source_thread_id: uuid.UUID | None = None
    source_message_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID | None = None
    accepted_by_user_id: uuid.UUID | None = None
    rejected_by_user_id: uuid.UUID | None = None
    accepted_at: datetime | None = None
    rejected_at: datetime | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AssistantMemoryAcceptRequest(BaseModel):
    content: str | None = Field(None, min_length=1, max_length=1000)
    override_memory_id: uuid.UUID | None = None


class AssistantMemoryUpdateRequest(BaseModel):
    content: str | None = Field(None, min_length=1, max_length=1000)
    status: AssistantMemoryStatus | None = None
    surface: Literal["all", "assistant", "topic", "article", "image", "script"] | None = None
    is_active: bool | None = None
    override_memory_id: uuid.UUID | None = None


class AssistantActionResponse(BaseModel):
    message_id: uuid.UUID
    action_id: str
    status: Literal["pending", "executing", "executed", "failed", "cancelled"]
    result: dict[str, Any] | None = None
    error: str | None = None


def _safe_action_result(value: dict[str, Any]) -> dict[str, Any]:
    allowed = {"id", "status", "type", "title", "name", "object_type", "created_at", "updated_at"}
    return {key: item for key, item in value.items() if key in allowed and isinstance(item, (str, int, float, bool, type(None)))}
