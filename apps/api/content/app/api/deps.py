from typing import Annotated
import uuid

from fastapi import Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings
from app.models.user import User
from app.security_roles import can_manage_content_accounts, content_access_enabled, is_super_admin

# Re-export for convenience
DBSession = Annotated["AsyncSession", Depends(get_db)]


def pagination_params(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
) -> dict[str, int]:
    return {"page": page, "page_size": page_size}


PaginationDep = Annotated[dict[str, int], Depends(pagination_params)]


def _global_admin_emails() -> set[str]:
    return {
        item.strip().lower()
        for item in (settings.CONTENT_GLOBAL_ADMIN_EMAILS or "").split(",")
        if item.strip()
    }


def is_global_admin_user(user: User | None) -> bool:
    return is_super_admin(user)


async def promote_configured_super_admin(db: AsyncSession, user: User) -> User:
    """Persist the existing deployment allowlist into the explicit role.

    This is a one-way migration bridge, not a runtime `is_admin` fallback.
    """
    if user.content_role != "super_admin" and user.email.lower() in _global_admin_emails():
        user.content_role = "super_admin"
        user.content_enabled = True
        user.is_admin = True  # compatibility mirror only
        await db.commit()
        await db.refresh(user)
    return user


async def require_admin_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Require a real authenticated admin account.

    Middleware sentinels such as ``api-token`` and ``no-auth`` are
    deliberately rejected here: they are not User rows and must not be able to
    read secrets or perform platform administration.
    """

    uid = getattr(request.state, "user_id", None)
    try:
        user_id = uuid.UUID(str(uid))
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Admin sign-in required")

    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Admin sign-in required")
    if not content_access_enabled(user):
        raise HTTPException(status_code=403, detail="Content access is not enabled")
    if not can_manage_content_accounts(user):
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return user


async def require_owner(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> str:
    """Backward-compatible owner dependency, now backed by real admin auth."""

    user = await require_admin_user(request, db)
    return str(user.id)


async def require_global_admin_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await require_admin_user(request, db)
    user = await promote_configured_super_admin(db, user)
    if not is_global_admin_user(user):
        raise HTTPException(status_code=403, detail="Global admin privileges required")
    return user
