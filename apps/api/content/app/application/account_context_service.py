from __future__ import annotations

import logging
import uuid

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asset import Asset
from app.models.brandkit import BrandKit
from app.models.creation import Creation
from app.models.knowledge_item import KnowledgeItem
from app.models.offer import Offer
from app.models.user import User
from app.application.domain_grant_service import content_access_granted, domain_access_granted
from app.security_roles import is_super_admin, is_workspace_admin

NON_USER_SENTINELS = frozenset({"api-token", "no-auth"})
logger = logging.getLogger(__name__)


def is_global_admin_account(user: User | None) -> bool:
    return is_super_admin(user)


def _workspace_header(request: Request) -> uuid.UUID | None:
    raw = request.headers.get("x-workspace-id") or request.headers.get("X-Workspace-Id")
    if not raw:
        return None
    try:
        return uuid.UUID(str(raw))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid X-Workspace-Id")


async def get_request_user(db: AsyncSession, request: Request) -> User | None:
    raw_uid = getattr(request.state, "user_id", None)
    logger.info(
        "get_request_user path=%s raw_uid=%r cookies=%s",
        getattr(request.url, "path", "?"),
        raw_uid,
        sorted(request.cookies.keys()),
    )
    if not raw_uid or raw_uid in NON_USER_SENTINELS:
        return None
    try:
        user_id = uuid.UUID(str(raw_uid))
    except (TypeError, ValueError):
        return None
    user = await db.get(User, user_id)
    logger.info(
        "get_request_user resolved path=%s user_found=%s content_role=%s workspace_id=%s",
        getattr(request.url, "path", "?"),
        bool(user),
        getattr(user, "content_role", None),
        getattr(user, "workspace_id", None),
    )
    return user


async def require_request_user(db: AsyncSession, request: Request, domain: str = "content") -> User:
    user = await get_request_user(db, request)
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if not await domain_access_granted(db, user, domain):
        raise HTTPException(
            status_code=403,
            detail="Content access is not enabled" if domain == "content" else "DAM access is not enabled",
        )
    return user


async def list_accessible_workspace_ids(db: AsyncSession, request: Request) -> set[uuid.UUID] | None:
    user = await get_request_user(db, request)
    if not user:
        return set()
    if not await content_access_granted(db, user):
        raise HTTPException(status_code=403, detail="Content access is not enabled")
    if is_global_admin_account(user):
        return None
    if user.workspace_id:
        return {user.workspace_id}
    return set()


async def get_single_account_workspace_id(db: AsyncSession, request: Request) -> uuid.UUID | None:
    user = await get_request_user(db, request)
    if not user:
        return None
    return user.workspace_id


def _forbidden(detail: str = "Resource not accessible for this account") -> HTTPException:
    return HTTPException(status_code=403, detail=detail)


async def enforce_request_workspace_id(
    db: AsyncSession,
    request: Request,
    workspace_id: uuid.UUID | None,
    domain: str = "content",
) -> uuid.UUID | None:
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if not await domain_access_granted(db, user, domain):
        raise HTTPException(
            status_code=403,
            detail="Content access is not enabled" if domain == "content" else "DAM access is not enabled",
        )
    requested = _workspace_header(request) or workspace_id
    if is_global_admin_account(user):
        return requested
    if not user.workspace_id:
        raise _forbidden("This account is not bound to a workspace")
    if requested and requested != user.workspace_id:
        raise _forbidden()
    return user.workspace_id


async def require_account_workspace_id(db: AsyncSession, request: Request) -> uuid.UUID:
    user = await require_request_user(db, request)
    requested = _workspace_header(request)
    if is_global_admin_account(user) and requested:
        return requested
    if is_workspace_admin(user) and user.workspace_id is None:
        raise _forbidden("Admin account is not bound to a workspace")
    if user.workspace_id is None:
        raise _forbidden("This account is not bound to a workspace")
    return user.workspace_id


async def resolve_request_workspace_scope(
    db: AsyncSession,
    request: Request,
    *,
    allow_admin_all: bool = True,
) -> uuid.UUID | None:
    """Resolve the workspace scope implied by the current authenticated account.

    Non-admin accounts must always be bound to exactly one workspace. Returning
    ``None`` for an unbound non-admin silently widens downstream queries into
    "all workspaces", which is the opposite of multi-tenant isolation. Admins
    may still opt into the cross-workspace view by leaving ``allow_admin_all``
    enabled.
    """
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if not await content_access_granted(db, user):
        raise HTTPException(status_code=403, detail="Content access is not enabled")
    requested = _workspace_header(request)
    if is_global_admin_account(user):
        if requested:
            return requested
        if allow_admin_all:
            return None
    if user.workspace_id is None:
        raise _forbidden("This account is not bound to a workspace")
    if requested and requested != user.workspace_id:
        raise _forbidden()
    return user.workspace_id


async def _scope_belongs_to_workspace(
    db: AsyncSession,
    *,
    scope_type: str,
    scope_id: uuid.UUID,
    workspace_id: uuid.UUID,
) -> bool:
    if scope_type == "workspace":
        return scope_id == workspace_id
    if scope_type == "offer":
        stmt = select(Offer.id).where(Offer.id == scope_id, Offer.workspace_id == workspace_id)
        return (await db.execute(stmt)).scalar_one_or_none() is not None
    return False


async def ensure_scope_access(
    db: AsyncSession,
    request: Request,
    *,
    scope_type: str,
    scope_id: uuid.UUID,
) -> None:
    user = await get_request_user(db, request)
    logger.info(
        "ensure_scope_access path=%s scope_type=%s scope_id=%s has_user=%s content_role=%s workspace_id=%s",
        getattr(request.url, "path", "?"),
        scope_type,
        scope_id,
        bool(user),
        getattr(user, "content_role", None),
        getattr(user, "workspace_id", None),
    )
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if not await content_access_granted(db, user):
        raise HTTPException(status_code=403, detail="Content access is not enabled")
    if is_global_admin_account(user):
        return
    if not user.workspace_id:
        raise _forbidden("This account is not bound to a workspace")
    if not await _scope_belongs_to_workspace(
        db,
        scope_type=scope_type,
        scope_id=scope_id,
        workspace_id=user.workspace_id,
    ):
        raise _forbidden()


async def ensure_offer_access(db: AsyncSession, request: Request, offer_id: uuid.UUID) -> Offer:
    offer = await db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    await ensure_scope_access(db, request, scope_type="offer", scope_id=offer_id)
    return offer


async def ensure_brandkit_access(db: AsyncSession, request: Request, brandkit_id: uuid.UUID) -> BrandKit:
    kit = await db.get(BrandKit, brandkit_id)
    if not kit:
        raise HTTPException(status_code=404, detail="BrandKit not found")
    await ensure_scope_access(
        db,
        request,
        scope_type=kit.scope_type,
        scope_id=kit.scope_id,
    )
    return kit


async def ensure_creation_access(
    db: AsyncSession,
    request: Request,
    creation_id: uuid.UUID,
) -> Creation:
    creation = await db.get(Creation, creation_id)
    if not creation:
        raise HTTPException(status_code=404, detail="Creation not found")
    await ensure_scope_access(
        db,
        request,
        scope_type="workspace",
        scope_id=creation.workspace_id,
    )
    return creation


async def ensure_asset_access(db: AsyncSession, request: Request, asset_id: uuid.UUID) -> Asset:
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    await ensure_scope_access(
        db,
        request,
        scope_type=asset.scope_type,
        scope_id=asset.scope_id,
    )
    return asset


async def ensure_knowledge_access(
    db: AsyncSession,
    request: Request,
    knowledge_id: uuid.UUID,
) -> KnowledgeItem:
    item = await db.get(KnowledgeItem, knowledge_id)
    if not item:
        raise HTTPException(status_code=404, detail="Knowledge item not found")
    await ensure_scope_access(
        db,
        request,
        scope_type=item.scope_type,
        scope_id=item.scope_id,
    )
    return item
