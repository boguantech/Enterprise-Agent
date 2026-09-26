"""Content-owned synchronous DAM projection.

Content is the IAM authority.  Historically the DAM projection was produced by
an offline ETL that an operator had to run by hand, and the online "push" path
called the DAM IAM write route which answers ``409 CONTENT_IAM_AUTHORITY`` and
whose exception was swallowed -- so a live deployment never actually produced a
DAM member.

This module writes the projection synchronously instead.  Only the ``dam``
schema is touched; the DAM IAM write HTTP routes stay disabled.  When the
``dam`` schema is absent (a Content-only deployment) the projection is a no-op.
"""

from __future__ import annotations

import datetime as dt
import logging
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.workspace import Workspace
from app.security_roles import DAM_ROLES, default_dam_role

logger = logging.getLogger(__name__)

_dam_schema_state: bool | None = None


def reset_dam_schema_cache() -> None:
    """Test hook: forget the cached schema probe."""
    global _dam_schema_state
    _dam_schema_state = None


async def dam_schema_present(db: AsyncSession) -> bool:
    global _dam_schema_state
    if _dam_schema_state is None:
        present = (
            await db.execute(
                text("SELECT count(*) FROM information_schema.schemata WHERE schema_name = 'dam'")
            )
        ).scalar_one()
        _dam_schema_state = bool(present)
    return _dam_schema_state


def resolve_dam_role(
    content_role: str,
    *,
    explicit: str | None = None,
    role_overrides: dict | None = None,
) -> str | None:
    """Single explicit mapping entry point.

    Precedence: explicit role > workspace override > default function.
    Returns ``None`` when the identity must not be projected into DAM.
    """
    if explicit is not None:
        if explicit not in DAM_ROLES:
            raise ValueError(f"invalid dam_role: {explicit}")
        return explicit

    override = (role_overrides or {}).get(content_role)
    if override is not None:
        if override not in DAM_ROLES:
            raise ValueError(f"invalid dam_role override for {content_role}: {override}")
        return override

    return default_dam_role(content_role)


async def sync_dam_projection(
    db: AsyncSession,
    *,
    user: User,
    workspace: Workspace,
    dam_role: str,
) -> bool:
    """Create or refresh ``dam.users`` / ``dam.workspace_members``.

    Never writes ``dam_pending``: a missing role is a programming error, not a
    business state.
    """
    if dam_role not in DAM_ROLES:
        raise ValueError(f"DAM projection requires a concrete role, got {dam_role!r}")

    if not await dam_schema_present(db):
        logger.info("dam schema absent, skipping DAM projection", extra={"user_id": str(user.id)})
        return False

    actor_id = user.dam_actor_id or uuid.uuid4()
    dam_workspace_id = workspace.dam_workspace_id or uuid.uuid4()
    now = dt.datetime.now(dt.timezone.utc)

    await db.execute(
        text(
            """
            INSERT INTO dam.workspaces (id, name, content_enabled, status)
            VALUES (:id, :name, true, 'active')
            ON CONFLICT (id) DO UPDATE
            SET name = EXCLUDED.name, content_enabled = true, status = 'active'
            """
        ),
        {"id": dam_workspace_id, "name": f"{workspace.name} · DAM"},
    )

    await db.execute(
        text(
            """
            INSERT INTO dam.users (id, email, display_name, is_super_admin, status)
            VALUES (:id, :email, :display_name, :is_super_admin, 'active')
            ON CONFLICT (id) DO UPDATE
            SET email = EXCLUDED.email,
                display_name = EXCLUDED.display_name,
                is_super_admin = EXCLUDED.is_super_admin,
                status = 'active'
            """
        ),
        {
            "id": actor_id,
            "email": user.email,
            "display_name": user.email.split("@", 1)[0],
            "is_super_admin": user.content_role == "super_admin",
        },
    )

    await db.execute(
        text(
            """
            INSERT INTO dam.workspace_members (id, user_id, workspace_id, dam_role, content_role)
            VALUES (gen_random_uuid(), :user_id, :workspace_id, :dam_role, 'none')
            ON CONFLICT (user_id, workspace_id) DO UPDATE
            SET dam_role = EXCLUDED.dam_role, content_role = 'none'
            """
        ),
        {"user_id": actor_id, "workspace_id": dam_workspace_id, "dam_role": dam_role},
    )

    workspace.dam_workspace_id = dam_workspace_id
    workspace.dam_binding_enabled = True
    workspace.dam_binding_verified_at = now
    user.dam_actor_id = actor_id
    user.dam_binding_enabled = True
    user.dam_binding_verified_at = now
    await db.flush()
    return True


async def remove_dam_projection(db: AsyncSession, *, user: User) -> None:
    """Drop the DAM rows for an identity that lost DAM access."""
    if user.dam_actor_id is not None and await dam_schema_present(db):
        await db.execute(
            text("DELETE FROM dam.workspace_members WHERE user_id = :id"),
            {"id": user.dam_actor_id},
        )
        await db.execute(text("DELETE FROM dam.users WHERE id = :id"), {"id": user.dam_actor_id})

    user.dam_actor_id = None
    user.dam_binding_enabled = False
    user.dam_binding_verified_at = None
    await db.flush()
