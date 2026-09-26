from __future__ import annotations

import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.security_roles import DAM_ROLES, effective_content_access


async def get_domain_grant(db: AsyncSession, workspace_id: uuid.UUID, domain: str) -> WorkspaceDomainGrant | None:
    return (await db.execute(select(WorkspaceDomainGrant).where(WorkspaceDomainGrant.workspace_id == workspace_id, WorkspaceDomainGrant.domain == domain))).scalar_one_or_none()


async def content_access_granted(db: AsyncSession, user: object | None) -> bool:
    """Domain-aware Content gate.

    A Content role is necessary but not sufficient: the identity's Workspace must
    actually sell the Content domain.  An unsold domain fails closed for every
    account in that Workspace, including its administrator.
    """
    workspace_id = getattr(user, "workspace_id", None)
    if workspace_id is None:
        return False
    grant = await get_domain_grant(db, workspace_id, "content")
    return effective_content_access(user, grant)


async def dam_access_granted(db: AsyncSession, user: object | None) -> bool:
    """Domain-aware DAM gate.

    Mirror of :func:`content_access_granted` for the DAM domain. An identity may
    hold no Content role at all (``content_role='none'``) and still be a valid
    DAM-only account, so Content access MUST NOT be used as a proxy here. DAM
    access requires the Workspace to sell the DAM domain and the identity to hold
    a real DAM binding; anything else fails closed.
    """
    workspace_id = getattr(user, "workspace_id", None)
    if workspace_id is None:
        return False
    if not getattr(user, "dam_actor_id", None):
        return False
    if not getattr(user, "dam_binding_enabled", False):
        return False
    grant = await get_domain_grant(db, workspace_id, "dam")
    return bool(grant and grant.enabled)


async def domain_access_granted(db: AsyncSession, user: object | None, domain: str) -> bool:
    """Single dispatch point for per-domain access checks."""
    if domain == "content":
        return await content_access_granted(db, user)
    if domain == "dam":
        return await dam_access_granted(db, user)
    raise ValueError("Invalid domain")


def validate_role_overrides(overrides: dict | None) -> dict:
    values = overrides or {}
    for role, dam_role in values.items():
        if role not in {"super_admin", "workspace_admin", "content_user"} or dam_role not in DAM_ROLES:
            raise ValueError("Invalid DAM role override")
    return values


async def upsert_domain_grant(db: AsyncSession, *, workspace_id: uuid.UUID, domain: str, enabled: bool, role_overrides: dict | None = None, actor_id: uuid.UUID | None = None) -> WorkspaceDomainGrant:
    if domain not in {"content", "dam"}:
        raise ValueError("Invalid domain")
    row = await get_domain_grant(db, workspace_id, domain)
    if row is None:
        row = WorkspaceDomainGrant(workspace_id=workspace_id, domain=domain)
        db.add(row)
    row.enabled = enabled
    row.role_overrides = validate_role_overrides(role_overrides)
    row.updated_by = actor_id
    await db.flush()
    return row
