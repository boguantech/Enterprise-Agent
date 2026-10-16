from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.libs.password import hash_password, validate_password, verify_password
from app.models.workspace import Workspace
from app.models.user import User
from app.application.dam_projection_service import resolve_dam_role, sync_dam_projection
from app.application.domain_grant_service import get_domain_grant, upsert_domain_grant

logger = logging.getLogger(__name__)


async def sync_user_dam_access(
    db: AsyncSession, user: User, *, dam_role: str | None = None, dam_access: bool = True
) -> None:
    """Project the identity into the DAM schema when the workspace sells DAM.

    Content owns the projection, so it is written synchronously here rather than
    through the DAM IAM write route (which answers 409) or an offline ETL.

    Both account creation and every later Content-side authority change route
    through this one function.  Re-enabling DAM must never require the offline
    binding import, so an authority change re-projects the identity here instead
    of leaving ``dam_binding_enabled`` false until an operator replays a
    manifest.

    ``dam_access=False`` is the ``access='content'`` boundary: the identity holds
    a Content role but was never granted the DAM domain, so it must produce no
    DAM rows at all.  Without this the default ``content_role -> dam_role``
    mapping would project a pure-Content account into ``dam.users`` and
    ``dam.workspace_members``, and the pure-Content boundary would only be
    expressible by the Golden Seed's email special case.
    """
    if not dam_access:
        return
    if not user.workspace_id:
        return
    workspace = await db.get(Workspace, user.workspace_id)
    if workspace is None:
        return
    grant = await get_domain_grant(db, workspace.id, "dam")
    if grant is None or not grant.enabled:
        return
    resolved = resolve_dam_role(
        user.content_role, explicit=dam_role, role_overrides=grant.role_overrides
    )
    if resolved is None:
        return
    await sync_dam_projection(db, user=user, workspace=workspace, dam_role=resolved)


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
        workspace_id=workspace.id,
    )
    db.add(user)
    await db.flush()
    # An empty installation has no seeded grants, and every Content surface --
    # including `/admin/workspaces/{id}/domain-grants`, the only route that can
    # sell a domain -- fails closed for a Workspace that does not sell Content
    # (`domain_grant_service.content_access_granted`). Without this row the first
    # administrator could never open the console that sells it, so first-run
    # setup sells Content for the Workspace it creates. DAM stays unsold: binding
    # it requires a verified projection and remains a separate step.
    await upsert_domain_grant(
        db, workspace_id=workspace.id, domain="content", enabled=True, actor_id=user.id
    )
    await sync_user_dam_access(db, user)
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
    dam_role: str | None = None,
    dam_access: bool = True,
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
        workspace_id=workspace.id,
        quota_policy_id=quota_policy_id,
    )
    db.add(user)
    await db.flush()
    await sync_user_dam_access(db, user, dam_role=dam_role, dam_access=dam_access)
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
    # Authentication is domain-neutral: a pure-DAM identity signs in through the
    # very same entry point.  Content authorization is enforced by the domain
    # gate on each request, not by refusing to mint the session.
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




