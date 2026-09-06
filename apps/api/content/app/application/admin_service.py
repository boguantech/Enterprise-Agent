from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import create_managed_account, update_password
from app.application.capability_preset_service import migrate_media_defaults_to_presets
from app.application.channel_secrets import decrypt_secret_map, encrypt_secret_map
from app.application.provider_catalog import get_provider_definition, infer_provider_kind
from app.application.media_provider_service import validate_credentials as legacy_validate_credentials
from app.application.provider_access_service import (
    authorize_provider,
    list_authorizations,
    revoke_provider,
)
from app.exceptions import AppError, NotFoundError
from app.models.account_quota_policy import AccountQuotaPolicy
from app.models.capability_preset import CapabilityPreset
from app.models.content_audit_record import ContentAuditRecord
from app.models.media_provider_config import MediaProviderConfig
from app.models.usage_event import UsageEvent
from app.models.user import User
from app.models.workspace import Workspace
from app.security_roles import is_super_admin, is_workspace_admin
from app.schemas.admin import (
    AccountCreateRequest,
    AccountResetPasswordRequest,
    AccountResponse,
    AccountUpdateRequest,
    CapabilityPresetCreate,
    CapabilityPresetResponse,
    CapabilityPresetUpdate,
    ContentAuditRecordResponse,
    ProviderConfigAdminCreate,
    ProviderConfigAdminResponse,
    ProviderConfigAdminUpdate,
    QuotaPolicyCreate,
    QuotaPolicyResponse,
    QuotaPolicyUpdate,
    UsageEventResponse,
)
from app.schemas.provider_access import (
    ProviderAuthorizationCreate,
    ProviderAuthorizationRevoke,
)


def _provider_response(row: MediaProviderConfig) -> ProviderConfigAdminResponse:
    credentials = decrypt_secret_map(row.credentials or {})
    return ProviderConfigAdminResponse(
        id=str(row.id),
        provider_kind=row.provider_kind or "",
        provider_code=row.provider_code or row.provider,
        label=row.label,
        display_name_internal=row.display_name_internal,
        has_credentials=bool(credentials),
        credential_keys=sorted(credentials.keys()),
        defaults=dict(row.defaults or {}),
        is_active=row.is_active,
        is_internal_only=row.is_internal_only,
    )


def _preset_response(row: CapabilityPreset) -> CapabilityPresetResponse:
    return CapabilityPresetResponse(
        id=str(row.id),
        capability=row.capability,
        preset_name=row.preset_name,
        provider_config_id=str(row.provider_config_id) if row.provider_config_id else None,
        quota_policy_id=str(row.quota_policy_id) if row.quota_policy_id else None,
        model_code=row.model_code,
        voice_id=row.voice_id,
        is_default=row.is_default,
        is_active=row.is_active,
    )


def _quota_response(row: AccountQuotaPolicy) -> QuotaPolicyResponse:
    return QuotaPolicyResponse.model_validate(row, from_attributes=True)


def _account_response(row: User) -> AccountResponse:
    if row.dam_actor_id is None:
        dam_binding_status = "unbound"
    elif not row.dam_binding_enabled:
        dam_binding_status = "disabled"
    elif row.dam_binding_verified_at is None:
        dam_binding_status = "unverified"
    else:
        dam_binding_status = "verified"
    return AccountResponse(
        id=str(row.id),
        email=row.email,
        is_active=row.is_active,
        content_role=row.content_role,
        content_enabled=row.content_enabled,
        is_global_admin=row.content_role == "super_admin",
        dam_binding_status=dam_binding_status,
        workspace_id=str(row.workspace_id) if row.workspace_id else None,
        quota_policy_id=str(row.quota_policy_id) if row.quota_policy_id else None,
    )


def _usage_response(row: UsageEvent) -> UsageEventResponse:
    return UsageEventResponse(
        id=str(row.id),
        account_id=str(row.account_id) if row.account_id else None,
        workspace_id=str(row.workspace_id) if row.workspace_id else None,
        capability=row.capability,
        preset_id=str(row.preset_id) if row.preset_id else None,
        provider_code=row.provider_code,
        model_code=row.model_code,
        request_units=row.request_units,
        output_units=row.output_units,
        status=row.status,
        error_code=row.error_code,
        object_type=row.object_type,
        object_id=str(row.object_id) if row.object_id else None,
        usage_ref=row.usage_ref,
        detail_json=row.detail_json,
        error_message=row.error_message,
        created_at=row.created_at.isoformat() if row.created_at else "",
    )


async def list_provider_authorizations(
    db: AsyncSession,
    *,
    provider_kind: str | None = None,
    provider_config_id: uuid.UUID | None = None,
    workspace_id: uuid.UUID | None = None,
):
    return await list_authorizations(
        db,
        provider_kind=provider_kind,
        provider_config_id=provider_config_id,
        workspace_id=workspace_id,
    )


async def create_provider_authorization(
    db: AsyncSession,
    data: ProviderAuthorizationCreate,
    actor: User,
):
    return await authorize_provider(
        db,
        provider_kind=data.provider_kind,
        provider_config_id=data.provider_config_id,
        workspace_id=data.workspace_id,
        actor=actor,
        capability_scope=data.capability_scope,
        reason=data.reason,
    )


async def revoke_provider_authorization(
    db: AsyncSession,
    authorization_id: uuid.UUID,
    data: ProviderAuthorizationRevoke,
    actor: User,
):
    return await revoke_provider(
        db,
        authorization_id=authorization_id,
        actor=actor,
        reason=data.reason,
    )


def _audit_response(row: ContentAuditRecord) -> ContentAuditRecordResponse:
    return ContentAuditRecordResponse(
        id=str(row.id),
        account_id=str(row.account_id) if row.account_id else None,
        workspace_id=str(row.workspace_id) if row.workspace_id else None,
        capability=row.capability,
        object_type=row.object_type,
        object_id=str(row.object_id) if row.object_id else None,
        status=row.status,
        request_summary=row.request_summary,
        output_summary=row.output_summary,
        moderation_flags=row.moderation_flags,
        operator_notes=row.operator_notes,
        created_at=row.created_at.isoformat() if row.created_at else "",
    )


def _assert_role_assignment(actor: User, workspace_id: uuid.UUID, content_role: str) -> None:
    if is_super_admin(actor):
        return
    if not is_workspace_admin(actor) or actor.workspace_id != workspace_id:
        raise AppError("ACCOUNT_SCOPE_FORBIDDEN", "Account is outside the current Workspace", 403)
    if content_role == "super_admin":
        raise AppError("ACCOUNT_ROLE_FORBIDDEN", "Workspace admins cannot grant super_admin", 403)


def _assert_account_scope(actor: User, target: User) -> None:
    if is_super_admin(actor):
        return
    if not is_workspace_admin(actor) or actor.workspace_id is None or target.workspace_id != actor.workspace_id:
        raise AppError("ACCOUNT_SCOPE_FORBIDDEN", "Account is outside the current Workspace", 403)
    if target.content_role == "super_admin":
        raise AppError("ACCOUNT_ROLE_FORBIDDEN", "Workspace admins cannot manage super_admin", 403)


async def create_account(db: AsyncSession, data: AccountCreateRequest, actor: User) -> AccountResponse:
    workspace_id = uuid.UUID(data.workspace_id)
    _assert_role_assignment(actor, workspace_id, data.content_role)
    try:
        user = await create_managed_account(
            db,
            email=data.email,
            password=data.password,
            workspace_id=workspace_id,
            quota_policy_id=uuid.UUID(data.quota_policy_id) if data.quota_policy_id else None,
            content_role=data.content_role,
            content_enabled=data.content_enabled,
        )
    except ValueError as exc:
        raise AppError("ACCOUNT_CREATE_FAILED", str(exc), 400) from exc
    return _account_response(user)


async def list_accounts(db: AsyncSession, actor: User) -> list[AccountResponse]:
    stmt = select(User).order_by(User.created_at.asc())
    if not is_super_admin(actor):
        if not is_workspace_admin(actor) or actor.workspace_id is None:
            raise AppError("ACCOUNT_SCOPE_FORBIDDEN", "Workspace administrator required", 403)
        stmt = stmt.where(User.workspace_id == actor.workspace_id, User.content_role != "super_admin")
    rows = (await db.execute(stmt)).scalars().all()
    return [_account_response(row) for row in rows]


async def update_account(db: AsyncSession, account_id: uuid.UUID, data: AccountUpdateRequest, actor: User) -> AccountResponse:
    user = await db.get(User, account_id)
    if not user:
        raise NotFoundError("User", str(account_id))
    _assert_account_scope(actor, user)
    payload = data.model_dump(exclude_unset=True)
    if "workspace_id" in payload and payload["workspace_id"]:
        workspace_id = uuid.UUID(payload["workspace_id"])
        workspace = await db.get(Workspace, workspace_id)
        if not workspace or not workspace.is_active:
            raise AppError("WORKSPACE_NOT_AVAILABLE", "Workspace is not available", 400)
        _assert_role_assignment(actor, workspace_id, payload.get("content_role", user.content_role))
        user.workspace_id = workspace_id
    if "quota_policy_id" in payload:
        user.quota_policy_id = uuid.UUID(payload["quota_policy_id"]) if payload["quota_policy_id"] else None
    if "is_active" in payload:
        user.is_active = bool(payload["is_active"])
    if "content_role" in payload:
        _assert_role_assignment(actor, user.workspace_id, payload["content_role"])
        user.content_role = payload["content_role"]
        user.is_admin = user.content_role in {"super_admin", "workspace_admin"}
    if "content_enabled" in payload:
        user.content_enabled = bool(payload["content_enabled"])
    await db.commit()
    await db.refresh(user)
    return _account_response(user)


async def deactivate_account(db: AsyncSession, account_id: uuid.UUID, actor: User) -> AccountResponse:
    return await update_account(db, account_id, AccountUpdateRequest(is_active=False), actor)


async def reset_account_password(
    db: AsyncSession,
    account_id: uuid.UUID,
    data: AccountResetPasswordRequest,
    actor: User,
) -> AccountResponse:
    user = await db.get(User, account_id)
    if not user:
        raise NotFoundError("User", str(account_id))
    _assert_account_scope(actor, user)
    await update_password(db, user, data.password)
    await db.refresh(user)
    return _account_response(user)


async def create_quota_policy(db: AsyncSession, data: QuotaPolicyCreate) -> QuotaPolicyResponse:
    row = AccountQuotaPolicy(**data.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _quota_response(row)


async def list_quota_policies(db: AsyncSession) -> list[QuotaPolicyResponse]:
    rows = (await db.execute(select(AccountQuotaPolicy).order_by(AccountQuotaPolicy.created_at.asc()))).scalars().all()
    return [_quota_response(row) for row in rows]


async def update_quota_policy(db: AsyncSession, policy_id: uuid.UUID, data: QuotaPolicyUpdate) -> QuotaPolicyResponse:
    row = await db.get(AccountQuotaPolicy, policy_id)
    if not row:
        raise NotFoundError("AccountQuotaPolicy", str(policy_id))
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    await db.commit()
    await db.refresh(row)
    return _quota_response(row)


async def create_provider_config(db: AsyncSession, data: ProviderConfigAdminCreate) -> ProviderConfigAdminResponse:
    definition = get_provider_definition(data.provider_code)
    if data.provider_kind not in definition.kinds:
        raise AppError(
            "PROVIDER_KIND_MISMATCH",
            f"{data.provider_code} does not support provider_kind={data.provider_kind}",
            400,
        )
    if definition.supports_remote_validation:
        provider_for_validation = data.provider_code
        if provider_for_validation in {"custom_tts", "seedance"}:
            provider_for_validation = "google"
        if data.provider_code in {"chanjing", "jogg", "google"}:
            await legacy_validate_credentials(data.provider_code, data.credentials)
    row = MediaProviderConfig(
        provider=data.provider_code,
        provider_kind=data.provider_kind,
        provider_code=data.provider_code,
        label=data.label,
        display_name_internal=data.display_name_internal or definition.display_name_internal,
        credentials=encrypt_secret_map(data.credentials),
        defaults=data.defaults,
        is_active=data.is_active,
        is_internal_only=True,
        secret_version="enc:v1",
        secret_redacted=True,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _provider_response(row)


async def list_provider_configs(db: AsyncSession) -> list[ProviderConfigAdminResponse]:
    rows = (await db.execute(select(MediaProviderConfig).order_by(MediaProviderConfig.created_at.asc()))).scalars().all()
    return [_provider_response(row) for row in rows]


async def update_provider_config(
    db: AsyncSession,
    provider_id: uuid.UUID,
    data: ProviderConfigAdminUpdate,
) -> ProviderConfigAdminResponse:
    row = await db.get(MediaProviderConfig, provider_id)
    if not row:
        raise NotFoundError("MediaProviderConfig", str(provider_id))
    payload = data.model_dump(exclude_unset=True)
    if "credentials" in payload and payload["credentials"] is not None:
        existing_credentials = decrypt_secret_map(row.credentials or {})
        merged_credentials = {**existing_credentials, **payload["credentials"]}
        payload["credentials"] = encrypt_secret_map(merged_credentials)
        row.secret_version = "enc:v1"
        row.secret_redacted = True
    for key, value in payload.items():
        setattr(row, key, value)
    if row.provider_code:
        row.provider_kind = infer_provider_kind(row.provider_code, row.provider_kind)
        row.provider = row.provider_code
    await db.commit()
    await db.refresh(row)
    return _provider_response(row)


async def create_capability_preset(db: AsyncSession, data: CapabilityPresetCreate) -> CapabilityPresetResponse:
    await migrate_media_defaults_to_presets(db)
    row = CapabilityPreset(
        capability=data.capability,
        preset_name=data.preset_name,
        provider_config_id=uuid.UUID(data.provider_config_id) if data.provider_config_id else None,
        quota_policy_id=uuid.UUID(data.quota_policy_id) if data.quota_policy_id else None,
        model_code=data.model_code,
        voice_id=data.voice_id,
        is_default=data.is_default,
        is_active=data.is_active,
    )
    if row.is_default:
        rows = (
            await db.execute(select(CapabilityPreset).where(CapabilityPreset.capability == row.capability))
        ).scalars().all()
        for existing in rows:
            existing.is_default = False
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _preset_response(row)


async def list_capability_presets(db: AsyncSession) -> list[CapabilityPresetResponse]:
    await migrate_media_defaults_to_presets(db)
    rows = (await db.execute(select(CapabilityPreset).order_by(CapabilityPreset.capability, CapabilityPreset.created_at.asc()))).scalars().all()
    return [_preset_response(row) for row in rows]


async def update_capability_preset(
    db: AsyncSession,
    preset_id: uuid.UUID,
    data: CapabilityPresetUpdate,
) -> CapabilityPresetResponse:
    row = await db.get(CapabilityPreset, preset_id)
    if not row:
        raise NotFoundError("CapabilityPreset", str(preset_id))
    payload = data.model_dump(exclude_unset=True)
    if "provider_config_id" in payload and payload["provider_config_id"]:
        payload["provider_config_id"] = uuid.UUID(payload["provider_config_id"])
    if "quota_policy_id" in payload and payload["quota_policy_id"]:
        payload["quota_policy_id"] = uuid.UUID(payload["quota_policy_id"])
    for key, value in payload.items():
        setattr(row, key, value)
    if row.is_default:
        siblings = (
            await db.execute(
                select(CapabilityPreset).where(
                    CapabilityPreset.capability == row.capability,
                    CapabilityPreset.id != row.id,
                )
            )
        ).scalars().all()
        for sibling in siblings:
            sibling.is_default = False
    await db.commit()
    await db.refresh(row)
    return _preset_response(row)


async def list_usage_events(
    db: AsyncSession,
    *,
    account_id: uuid.UUID | None = None,
    capability: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[UsageEventResponse], int]:
    stmt = select(UsageEvent)
    count_stmt = select(func.count()).select_from(UsageEvent)
    if account_id:
        stmt = stmt.where(UsageEvent.account_id == account_id)
        count_stmt = count_stmt.where(UsageEvent.account_id == account_id)
    if capability:
        stmt = stmt.where(UsageEvent.capability == capability)
        count_stmt = count_stmt.where(UsageEvent.capability == capability)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)
    rows = (
        await db.execute(
            stmt.order_by(UsageEvent.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return [_usage_response(row) for row in rows], total


async def list_content_audit_records(
    db: AsyncSession,
    *,
    account_id: uuid.UUID | None = None,
    capability: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ContentAuditRecordResponse], int]:
    stmt = select(ContentAuditRecord)
    count_stmt = select(func.count()).select_from(ContentAuditRecord)
    if account_id:
        stmt = stmt.where(ContentAuditRecord.account_id == account_id)
        count_stmt = count_stmt.where(ContentAuditRecord.account_id == account_id)
    if capability:
        stmt = stmt.where(ContentAuditRecord.capability == capability)
        count_stmt = count_stmt.where(ContentAuditRecord.capability == capability)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)
    rows = (
        await db.execute(
            stmt.order_by(ContentAuditRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return [_audit_response(row) for row in rows], total
