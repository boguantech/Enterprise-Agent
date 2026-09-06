from __future__ import annotations

import logging
import uuid
from datetime import datetime
from app.adapters.dam_iam_client import DamIAMClient

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.libs.password import hash_password, validate_password, verify_password
from app.models.workspace import Workspace
from app.models.user import User

logger = logging.getLogger(__name__)



async def _sync_user_to_dam(user: User) -> None:
    if not user.workspace_id:
        return
    try:
        data = await DamIAMClient().create_actor(
            content_user_id=user.id,
            email=user.email,
            workspace_id=user.workspace_id,
            content_role=user.content_role,
        )
        actor_id = data.get("actor_id")
        if actor_id:
            user.dam_actor_id = uuid.UUID(str(actor_id))
            user.dam_binding_enabled = True
            user.dam_binding_verified_at = datetime.utcnow()
    except Exception as exc:
        logger.warning("DAM IAM sync failed", extra={"user_id": str(user.id), "error": str(exc)})
async def needs_setup(db: AsyncSession) -> bool:
    result = await db.execute(select(func.count()).select_from(User))
    return result.scalar() == 0


async def create_admin(db: AsyncSession, email: str, password: str) -> User:
    if not validate_password(password):
        raise ValueError("Password must be at least 8 characters and contain both letters and numbers")
    workspace = Workspace(name="My Workspace")
    db.add(workspace)
    await db.flush()
    user = User(
        email=email.lower(),
        hashed_password=hash_password(password),
        is_admin=True,
        content_role="super_admin",
        content_enabled=True,
        workspace_id=workspace.id,
    )
    db.add(user)
    await db.flush()
    await _sync_user_to_dam(user)
    await db.commit()
    await db.refresh(user)
    return user


async def create_managed_account(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    workspace_id,
    quota_policy_id=None,
    content_role: str = "content_user",
    content_enabled: bool = True,
) -> User:
    if not validate_password(password):
        raise ValueError("Password must be at least 8 characters and contain both letters and numbers")
    existing = await get_user_by_email(db, email)
    if existing:
        raise ValueError("Account already exists")
    workspace = await db.get(Workspace, workspace_id)
    if not workspace or not workspace.is_active:
        raise ValueError("Workspace is not available")
    user = User(
        email=email.lower(),
        hashed_password=hash_password(password),
        is_admin=content_role in {"super_admin", "workspace_admin"},
        content_role=content_role,
        content_enabled=content_enabled,
        workspace_id=workspace.id,
        quota_policy_id=quota_policy_id,
    )
    db.add(user)
    await db.flush()
    await _sync_user_to_dam(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    result = await db.execute(select(User).where(User.email == email.lower()))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        raise ValueError("Incorrect email or password")
    if not user.is_active:
        raise ValueError("Account has been deactivated")
    if not user.content_enabled:
        raise ValueError("Content access is not enabled")
    if user.workspace_id:
        workspace = await db.get(Workspace, user.workspace_id)
        if not workspace or not workspace.is_active:
            raise ValueError("Workspace has been deactivated")
    return user


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower()))
    return result.scalar_one_or_none()


async def update_password(db: AsyncSession, user: User, new_password: str) -> None:
    if not validate_password(new_password):
        raise ValueError("Password must be at least 8 characters and contain both letters and numbers")
    user.hashed_password = hash_password(new_password)
    await db.commit()


async def update_email(db: AsyncSession, user: User, new_email: str) -> None:
    """Change a user's email. Caller must check uniqueness first — the
    DB unique constraint will also raise if violated, but a friendly
    pre-check produces a cleaner CLI error."""
    cleaned = (new_email or "").strip().lower()
    if not cleaned or "@" not in cleaned:
        raise ValueError("New email is empty or malformed")
    user.email = cleaned
    await db.commit()


async def send_reset_email(email: str, reset_url: str) -> None:
    from app.libs.mail import send_email

    subject = "BrandFlow - Password Reset"
    body = f"""Hello,

Please click the link below to reset your password (valid for 15 minutes):

{reset_url}

If you did not request a password reset, please ignore this email.
"""

    sent = await send_email(email, subject, body)
    if not sent:
        logger.warning(
            "Email not configured. Password reset URL: %s\n"
            "Self-hosted ops: configure mail in docker/.env, OR reset directly via:\n"
            "  docker compose exec app python -m app.cli reset-password --email %s --new-password <new>",
            reset_url, email,
        )




