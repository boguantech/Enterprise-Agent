"""Memory-system schemas — keep tight; the model is intentionally thin."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

# A memory either applies to a single product (offer) or to every offer
# under a workspace (cross-product brand rules).
MemoryScopeType = Literal["workspace", "offer"]

# Which generator consumes the preference. Keep this intentionally
# narrow: current prompt assemblers consume image and script rules; "all"
# is for true brand-wide generation preferences.
MemorySurface = Literal["all", "assistant", "topic", "article", "image", "script"]
MemoryStatus = Literal["candidate", "accepted", "rejected"]
MemoryType = Literal["rule", "preference", "prohibition"]

# Provenance — for audit and future "auto-suggest" UIs.
# 'manual' = user typed it via /offer.html memory tab.
# 'refine_capture' = user clicked "💾 记住" after a refine; source_ref
#   carries the parent job_id so we can trace which generation taught us.
# 'mcp' = saved by an external agent through the MCP tool.
MemorySource = Literal["manual", "refine_capture", "mcp"]


class MemoryCreate(BaseModel):
    """Body for POST /api/v1/memories."""

    scope_type: MemoryScopeType
    scope_id: UUID
    content: str = Field(..., min_length=1, max_length=500)
    surface: MemorySurface = "all"
    # Server overrides this for non-manual flows; clients can omit.
    # When the cover panel chip submits, the request includes
    # source='refine_capture' + source_ref=<job_id>; manual UI submits
    # leave both unset (server defaults to 'manual').
    source: MemorySource = "manual"
    source_ref: str | None = Field(None, max_length=256)
    memory_type: MemoryType = "preference"
    status: MemoryStatus = "accepted"
    source_thread_id: UUID | None = None
    source_message_id: UUID | None = None


class MemoryUpdate(BaseModel):
    """Body for PATCH /api/v1/memories/{id}.

    All fields optional — caller specifies only what changes. Toggling
    is_active=False is the soft-delete path used by the UI's "stop
    using this preference" affordance; hard delete uses DELETE.
    """

    content: str | None = Field(None, min_length=1, max_length=500)
    surface: MemorySurface | None = None
    is_active: bool | None = None
    memory_type: MemoryType | None = None
    status: MemoryStatus | None = None
    override_memory_id: UUID | None = None


class MemoryResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    scope_type: MemoryScopeType
    scope_id: UUID
    surface: MemorySurface
    status: MemoryStatus
    memory_type: MemoryType
    confidence: float | None = None
    content: str
    source: MemorySource
    source_ref: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    source_thread_id: UUID | None = None
    source_message_id: UUID | None = None
    accepted_at: datetime | None = None
    rejected_at: datetime | None = None
    override_memory_id: UUID | None = None
    conflict_json: dict | None = None
    metadata_json: dict | None = None

    model_config = {"from_attributes": True}


class MemoryListResponse(BaseModel):
    """List endpoint result — flat array, no pagination needed at
    v1 caps (50 entries per scope)."""

    items: list[MemoryResponse]
