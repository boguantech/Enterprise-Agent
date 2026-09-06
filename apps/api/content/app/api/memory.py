"""Memory CRUD API.

Surface is intentionally thin (POST/GET/PATCH/DELETE on a flat resource)
because memory_service does the heavy lifting (scope merge, cap, audit).
The route layer's job is only:
  - Pydantic validation in / out
  - resolve query params → service args
  - map service exceptions → HTTP codes (handled centrally in app)

Two GET shapes:
  * GET /api/v1/memories?scope_type=offer&scope_id=... — exact-scope
    list, used by the offer.html management tab. Returns only the rows
    matching that literal (scope_type, scope_id) pair.
  * GET /api/v1/memories/for-offer/{offer_id} — merged view for the
    SAME offer + its workspace. Used when a UI needs to show "everything
    that applies to this offer right now". Mirrors the prompt-assembly
    contract.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.application.memory_service import (
    add_memory,
    delete_memory,
    list_memories_by_scope,
    list_memories_for_offer,
    update_memory,
)
from app.application.account_context_service import ensure_scope_access
from app.api.deps import require_admin_user
from app.exceptions import NotFoundError
from app.models.workspace import Workspace
from app.models.offer import Offer
from app.schemas.memory import (
    MemoryCreate,
    MemoryListResponse,
    MemoryResponse,
    MemoryUpdate,
)

router = APIRouter(prefix="/memories", tags=["memory"])


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
async def create_memory(
    data: MemoryCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    await ensure_scope_access(db, request, scope_type=data.scope_type, scope_id=data.scope_id)
    entry = await add_memory(
        db,
        scope_type=data.scope_type,
        scope_id=data.scope_id,
        content=data.content,
        surface=data.surface,
        source=data.source,
        source_ref=data.source_ref,
        status=data.status,
        memory_type=data.memory_type,
        source_thread_id=data.source_thread_id,
        source_message_id=data.source_message_id,
        created_by_user_id=_admin.id,
    )
    return MemoryResponse.model_validate(entry)


@router.get("", response_model=MemoryListResponse)
async def list_memories(
    request: Request,
    scope_type: str | None = Query(None, pattern="^(workspace|offer)$"),
    scope_id: uuid.UUID | None = Query(None),
    surface: str | None = Query(None, pattern="^(all|assistant|topic|article|image|script)$"),
    active_only: bool = Query(True),
    status_filter: str | None = Query(None, alias="status", pattern="^(candidate|accepted|rejected|all)$"),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    """Exact-scope listing for the management UI.

    Caller must supply either both scope_type and scope_id, or neither
    (in which case all memories under the resolved workspace are
    returned). The frontend tab on /offer.html?id=X always passes
    both, narrowed to that offer.

    The workspace_id is derived from scope_id (the offer's workspace or
    the workspace itself) so the caller doesn't have to know it. When
    no scope is given, we fall back to the only workspace in a
    single-tenant install.
    """
    workspace_id = await _resolve_workspace_id_for_query(db, scope_type, scope_id)
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    items = await list_memories_by_scope(
        db,
        workspace_id=workspace_id,
        scope_type=scope_type,
        scope_id=scope_id,
        surface=surface,
        active_only=active_only,
        status=status_filter,
    )
    return MemoryListResponse(items=[MemoryResponse.model_validate(m) for m in items])


@router.get("/for-offer/{offer_id}", response_model=MemoryListResponse)
async def list_for_offer(
    offer_id: uuid.UUID,
    request: Request,
    surface: str | None = Query(None, pattern="^(all|assistant|topic|article|image|script)$"),
    active_only: bool = Query(True),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    """Merged view: offer-scoped + workspace-scoped, in prompt order
    (most-specific first, newest first within each tier). Mirrors the
    contract every prompt assembler uses internally."""
    await ensure_scope_access(db, request, scope_type="offer", scope_id=offer_id)
    items = await list_memories_for_offer(
        db,
        offer_id=offer_id,
        surface=surface,
        active_only=active_only,
    )
    return MemoryListResponse(items=[MemoryResponse.model_validate(m) for m in items])


@router.patch("/{memory_id}", response_model=MemoryResponse)
async def patch(
    memory_id: uuid.UUID,
    data: MemoryUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    from app.models.memory_entry import MemoryEntry
    entry = await db.get(MemoryEntry, memory_id)
    if entry is None:
        from app.exceptions import NotFoundError
        raise NotFoundError("MemoryEntry", str(memory_id))
    await ensure_scope_access(db, request, scope_type=entry.scope_type, scope_id=entry.scope_id)
    entry = await update_memory(
        db,
        memory_id,
        content=data.content,
        surface=data.surface,
        is_active=data.is_active,
        memory_type=data.memory_type,
        override_memory_id=data.override_memory_id,
    )
    return MemoryResponse.model_validate(entry)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove(
    memory_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    # DELETE is admin-only and is deliberately hard-delete for explicit cleanup.
    from app.models.memory_entry import MemoryEntry
    entry = await db.get(MemoryEntry, memory_id)
    if entry is None:
        raise NotFoundError("MemoryEntry", str(memory_id))
    await ensure_scope_access(db, request, scope_type=entry.scope_type, scope_id=entry.scope_id)
    await delete_memory(db, memory_id)


# ── helper ──


async def _resolve_workspace_id_for_query(
    db: AsyncSession,
    scope_type: str | None,
    scope_id: uuid.UUID | None,
) -> uuid.UUID:
    """When the caller passed (scope_type, scope_id), derive workspace
    from those. Otherwise fall back to the single configured workspace
    (we're a single-user product — multiple workspaces exist as a
    feature but the typical install has one)."""
    if scope_type == "workspace" and scope_id is not None:
        return scope_id
    if scope_type == "offer" and scope_id is not None:
        offer = await db.get(Offer, scope_id)
        if offer is None:
            raise NotFoundError("Offer", str(scope_id))
        return offer.workspace_id

    # No scope filter — pick the first workspace. In single-tenant
    # installs this is unambiguous; in multi-workspace installs the
    # frontend always sends a scope, so this branch is rarely hit.
    from sqlalchemy import select
    workspace = (await db.execute(select(Workspace).limit(1))).scalar_one_or_none()
    if workspace is None:
        raise NotFoundError("Workspace", "no workspace configured")
    return workspace.id
