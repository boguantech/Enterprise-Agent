from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.channel_secrets import decrypt_secret, decrypt_secret_map
from app.exceptions import AppError, NotFoundError
from app.models.llm_config import LLMConfig
from app.models.media_provider_config import MediaProviderConfig
from app.models.provider_workspace_authorization import ProviderWorkspaceAuthorization
from app.models.user import User
from app.models.workspace import Workspace

LLM_PROVIDER_KIND = "llm"
MEDIA_PROVIDER_KIND = "media"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _provider_exists(
    db: AsyncSession,
    *,
    provider_kind: str,
    provider_config_id: uuid.UUID,
) -> bool:
    if provider_kind == LLM_PROVIDER_KIND:
        return await db.get(LLMConfig, provider_config_id) is not None
    if provider_kind == MEDIA_PROVIDER_KIND:
        return await db.get(MediaProviderConfig, provider_config_id) is not None
    return False


async def authorize_provider(
    db: AsyncSession,
    *,
    provider_kind: str,
    provider_config_id: uuid.UUID,
    workspace_id: uuid.UUID,
    actor: User,
    capability_scope: list[str] | None = None,
    reason: str | None = None,
) -> ProviderWorkspaceAuthorization:
    if not await _provider_exists(
        db, provider_kind=provider_kind, provider_config_id=provider_config_id
    ):
        raise NotFoundError("ProviderConfig", str(provider_config_id))
    if await db.get(Workspace, workspace_id) is None:
        raise NotFoundError("Workspace", str(workspace_id))

    result = await db.execute(
        select(ProviderWorkspaceAuthorization).where(
            ProviderWorkspaceAuthorization.provider_kind == provider_kind,
            ProviderWorkspaceAuthorization.provider_config_id == provider_config_id,
            ProviderWorkspaceAuthorization.workspace_id == workspace_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = ProviderWorkspaceAuthorization(
            provider_kind=provider_kind,
            provider_config_id=provider_config_id,
            workspace_id=workspace_id,
            capability_scope=sorted(set(capability_scope or [])) or None,
            is_active=True,
            created_by_user_id=actor.id,
            reason=reason,
        )
        db.add(row)
    else:
        row.capability_scope = sorted(set(capability_scope or [])) or None
        row.is_active = True
        row.revoked_at = None
        row.revoked_by_user_id = None
        row.reason = reason
    await db.commit()
    await db.refresh(row)
    return row


async def revoke_provider(
    db: AsyncSession,
    *,
    authorization_id: uuid.UUID,
    actor: User,
    reason: str | None = None,
) -> ProviderWorkspaceAuthorization:
    row = await db.get(ProviderWorkspaceAuthorization, authorization_id)
    if row is None:
        raise NotFoundError("ProviderWorkspaceAuthorization", str(authorization_id))
    row.is_active = False
    row.revoked_at = _now()
    row.revoked_by_user_id = actor.id
    if reason is not None:
        row.reason = reason
    await db.commit()
    await db.refresh(row)
    return row


async def list_authorizations(
    db: AsyncSession,
    *,
    provider_kind: str | None = None,
    provider_config_id: uuid.UUID | None = None,
    workspace_id: uuid.UUID | None = None,
) -> list[ProviderWorkspaceAuthorization]:
    stmt = select(ProviderWorkspaceAuthorization).order_by(
        ProviderWorkspaceAuthorization.created_at.desc()
    )
    if provider_kind:
        stmt = stmt.where(ProviderWorkspaceAuthorization.provider_kind == provider_kind)
    if provider_config_id:
        stmt = stmt.where(
            ProviderWorkspaceAuthorization.provider_config_id == provider_config_id
        )
    if workspace_id:
        stmt = stmt.where(ProviderWorkspaceAuthorization.workspace_id == workspace_id)
    return list((await db.execute(stmt)).scalars().all())


async def assert_provider_authorized(
    db: AsyncSession,
    *,
    provider_kind: str,
    provider_config_id: uuid.UUID,
    workspace_id: uuid.UUID | None,
    capability: str | None = None,
) -> ProviderWorkspaceAuthorization:
    if workspace_id is None:
        raise AppError(
            "PROVIDER_WORKSPACE_REQUIRED",
            "Provider 调用缺少 Workspace 作用域",
            403,
        )
    if not await _provider_exists(
        db, provider_kind=provider_kind, provider_config_id=provider_config_id
    ):
        raise AppError("PROVIDER_UNAVAILABLE", "Provider 不可用", 422)

    if provider_kind == LLM_PROVIDER_KIND:
        config = await db.get(LLMConfig, provider_config_id)
        if config is None or not config.is_active:
            raise AppError("PROVIDER_UNAVAILABLE", "Provider 不可用", 422)
        try:
            secret_available = bool(decrypt_secret(config.api_key))
        except Exception:
            secret_available = False
    else:
        config = await db.get(MediaProviderConfig, provider_config_id)
        if config is None or not config.is_active:
            raise AppError("PROVIDER_UNAVAILABLE", "Provider 不可用", 422)
        try:
            secret_available = bool(decrypt_secret_map(config.credentials or {}))
        except Exception:
            secret_available = False
    if not secret_available:
        raise AppError("PROVIDER_UNAVAILABLE", "Provider 不可用", 422)

    result = await db.execute(
        select(ProviderWorkspaceAuthorization).where(
            ProviderWorkspaceAuthorization.provider_kind == provider_kind,
            ProviderWorkspaceAuthorization.provider_config_id == provider_config_id,
            ProviderWorkspaceAuthorization.workspace_id == workspace_id,
            ProviderWorkspaceAuthorization.is_active.is_(True),
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise AppError("PROVIDER_WORKSPACE_UNAUTHORIZED", "Workspace 未获授权使用该 Provider", 403)
    scope = set(row.capability_scope or [])
    if scope and capability and capability not in scope:
        raise AppError("PROVIDER_CAPABILITY_UNAUTHORIZED", "Workspace 未获授权使用该能力", 403)
    return row
