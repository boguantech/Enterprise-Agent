from __future__ import annotations

import json
import re
import uuid

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import (
    create_managed_account,
    sync_user_dam_access,
    update_password,
)
from app.application.dam_identity_service import revoke_local_dam_binding
from app.application.dam_projection_service import dam_schema_present, remove_dam_projection
from app.application.domain_grant_service import upsert_domain_grant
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
from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.security_roles import DAM_ROLES as DAM_ROLES_SET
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
from app.schemas.workspace import DomainGrantResponse
from app.schemas.provider_access import (
    ProviderAuthorizationCreate,
    ProviderAuthorizationRevoke,
)


def _provider_response(row: MediaProviderConfig) -> ProviderConfigAdminResponse:
    """Project a provider config for the governance surface.

    The response carries ``has_credentials`` only. Neither the credential
    values nor the credential **key names** are sent: the governance surface is
    read by non-technical operators, and a key list such as
    ``["api_key", "base_url"]`` is an implementation detail that also leaks the
    credential structure to any client that can read the endpoint.
    """
    credentials = decrypt_secret_map(row.credentials or {})
    return ProviderConfigAdminResponse(
        id=str(row.id),
        provider_kind=row.provider_kind or "",
        provider_code=row.provider_code or row.provider,
        label=row.label,
        display_name_internal=row.display_name_internal,
        has_credentials=bool(credentials),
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
    """Serialize a quota policy.

    ``QuotaPolicyResponse`` declares ``id: str`` while the ORM column is a
    ``UUID``, so ``model_validate(..., from_attributes=True)`` raised a
    ``string_type`` ValidationError and turned every quota endpoint into a 500.
    The id is cast here instead of relaxing the schema, which keeps the HTTP
    contract unchanged for existing clients.
    """
    return QuotaPolicyResponse(
        id=str(row.id),
        name=row.name,
        daily_image_requests=row.daily_image_requests,
        daily_video_requests=row.daily_video_requests,
        daily_tts_characters=row.daily_tts_characters,
        max_concurrent_jobs=row.max_concurrent_jobs,
        is_active=row.is_active,
    )


async def _dam_roles_by_actor(db: AsyncSession, rows: list[User]) -> dict[uuid.UUID, str]:
    """Read the concrete DAM role for each projected actor.

    The role lives in the ``dam`` schema, which Content reads through raw SQL
    (the DAM IAM HTTP routes stay disabled). The join is scoped to the account's
    own Workspace projection, because an actor may hold a member row in each DAM
    Workspace. Returns an empty map when the schema is absent, i.e. a
    Content-only deployment.
    """
    actor_ids = [row.dam_actor_id for row in rows if row.dam_actor_id is not None]
    if not actor_ids or not await dam_schema_present(db):
        return {}
    result = await db.execute(
        text(
            """
            SELECT wm.user_id, wm.dam_role
            FROM dam.workspace_members AS wm
            JOIN public.workspaces AS w ON w.dam_workspace_id = wm.workspace_id
            JOIN public.users AS pu ON pu.workspace_id = w.id
            WHERE wm.user_id = ANY(:actor_ids)
              AND pu.dam_actor_id = wm.user_id
            """
        ),
        {"actor_ids": actor_ids},
    )
    return {actor_id: dam_role for actor_id, dam_role in result}


def _account_response(row: User, dam_role: str | None = None) -> AccountResponse:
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
        access="dam" if row.content_role == "none" else "both" if row.dam_actor_id else "content",
        is_global_admin=row.content_role == "super_admin",
        dam_binding_status=dam_binding_status,
        dam_role=dam_role if dam_role in DAM_ROLES_SET else None,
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


# ── Governance redaction ─────────────────────────────────────────────────────
#
# Observation (2026-09-19, real DB read): ``output_summary`` and
# ``request_summary`` arrive in two shapes -- a JSON object serialized as text
# (``{"changed_count":6,"result":"applied"}``) and a bare internal storage path
# (``/uploads/generated_images/<offer>/<hash>_<job>.png``). The governance
# surface is read by non-technical operators, so the projection strips internal
# filesystem/object-storage references before the payload leaves the server.
#
# Redaction stays on the server (see change design §决策 4): filtering in the
# browser would mean the internal path already crossed the network, and any new
# client would bypass the filter.

# Storage-shaped key names: values under them are internal references, dropped
# from the structured summaries (the key itself carries no operator meaning).
_INTERNAL_REF_KEY_TOKENS = (
    "path",
    "uri",
    "url",
    "storage",
    "bucket",
    "object_key",
    "file_key",
    "image_url",
    "video_url",
    "thumbnail_url",
)

# ``/uploads`` is the runtime storage mount; ``/api/v1`` is an internal API
# reference. Both are implementation detail, not operator configuration.
_INTERNAL_PATH_RE = re.compile(r"(?:/(?:uploads|api/v1))(?:/[^\s,\"'\]}]*)*")
_ACCESS_KEY_ID_RE = re.compile(r"\b(?:AKIA|LTAI|ASIA)[0-9A-Za-z]{8,}\b")
_PRESIGNED_URL_RE = re.compile(r"https?://[^\s\"'\]}]+", re.IGNORECASE)
_MAX_SUMMARY_LENGTH = 600


def _is_internal_ref_key(key: str) -> bool:
    lowered = key.lower()
    return any(token in lowered for token in _INTERNAL_REF_KEY_TOKENS)


def _scrub_text(value: str) -> str:
    scrubbed = _PRESIGNED_URL_RE.sub("[已脱敏]", value)
    scrubbed = _ACCESS_KEY_ID_RE.sub("[已脱敏]", scrubbed)
    scrubbed = _INTERNAL_PATH_RE.sub("[已脱敏]", scrubbed)
    return " ".join(scrubbed.split()).strip()


def _scrub_summary_value(value, *, key: str | None = None):
    """Recursively redact internal references from a decoded summary value.

    Structured payloads (``{"changed_count": 6, "result": "applied"}) survive
    intact except for storage-shaped keys; strings are scrubbed of internal
    paths; anything deeper than a few levels degrades to a scrub of its repr so
    a nested blob can never smuggle a path through.
    """
    if isinstance(value, dict):
        cleaned: dict = {}
        for item_key, item_value in value.items():
            key_text = str(item_key)
            if _is_internal_ref_key(key_text):
                continue
            cleaned[key_text] = _scrub_summary_value(item_value, key=key_text)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [_scrub_summary_value(item, key=key) for item in value]
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        return _scrub_text(value)
    return _scrub_text(str(value))


def _redact_summary(raw: str | None) -> str | None:
    """Redact one audit summary field, preserving JSON shape where present."""
    if raw is None:
        return None
    text_value = raw.strip()
    if not text_value:
        return raw
    decoded: object | None = None
    if text_value[0] in "{[":
        try:
            decoded = json.loads(text_value)
        except ValueError:
            decoded = None
    if decoded is not None:
        scrubbed = json.dumps(
            _scrub_summary_value(decoded), ensure_ascii=False, separators=(",", ":")
        )
    else:
        scrubbed = _scrub_text(text_value)
    return scrubbed[:_MAX_SUMMARY_LENGTH]


def _audit_response(row: ContentAuditRecord) -> ContentAuditRecordResponse:
    """Project one audit record, redacting internal references.

    ``request_summary`` / ``output_summary`` keep their structured (JSON) shape
    -- operators need ``changed_count`` / ``result`` -- but never expose an
    internal storage path, object-storage key or presigned URL.
    """
    return ContentAuditRecordResponse(
        id=str(row.id),
        account_id=str(row.account_id) if row.account_id else None,
        workspace_id=str(row.workspace_id) if row.workspace_id else None,
        capability=row.capability,
        object_type=row.object_type,
        object_id=str(row.object_id) if row.object_id else None,
        status=row.status,
        request_summary=_redact_summary(row.request_summary),
        output_summary=_redact_summary(row.output_summary),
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
    requested_role = "none" if data.access == "dam" else data.content_role
    _assert_role_assignment(actor, workspace_id, requested_role)
    try:
        user = await create_managed_account(
            db,
            email=data.email,
            password=data.password,
            workspace_id=workspace_id,
            quota_policy_id=uuid.UUID(data.quota_policy_id) if data.quota_policy_id else None,
            content_role=requested_role,
            dam_role=data.dam_role,
            # ``access='content'`` is the pure-Content boundary: no DAM domain was
            # sold to this account, so it must produce zero DAM projection rows.
            dam_access=data.access != "content",
        )
    except ValueError as exc:
        raise AppError("ACCOUNT_CREATE_FAILED", str(exc), 400) from exc
    dam_roles = await _dam_roles_by_actor(db, [user])
    return _account_response(user, dam_roles.get(user.dam_actor_id))


async def list_accounts(db: AsyncSession, actor: User) -> list[AccountResponse]:
    stmt = select(User).order_by(User.created_at.asc())
    if not is_super_admin(actor):
        if not is_workspace_admin(actor) or actor.workspace_id is None:
            raise AppError("ACCOUNT_SCOPE_FORBIDDEN", "Workspace administrator required", 403)
        stmt = stmt.where(User.workspace_id == actor.workspace_id, User.content_role != "super_admin")
    rows = list((await db.execute(stmt)).scalars().all())
    dam_roles = await _dam_roles_by_actor(db, rows)
    return [_account_response(row, dam_roles.get(row.dam_actor_id)) for row in rows]


async def update_account(db: AsyncSession, account_id: uuid.UUID, data: AccountUpdateRequest, actor: User) -> AccountResponse:
    user = await db.get(User, account_id)
    if not user:
        raise NotFoundError("User", str(account_id))
    _assert_account_scope(actor, user)
    payload = data.model_dump(exclude_unset=True)
    authority_changed = any(
        field in payload
        for field in ("workspace_id", "is_active", "content_role")
    )
    # Read the DAM role the projection already holds before the change, so a
    # ``content_role='none'`` (pure-DAM) account keeps the concrete role it was
    # created with: that role is not derivable from the Content role.
    previous_dam_role = None
    if authority_changed and user.dam_actor_id is not None:
        previous_dam_role = (await _dam_roles_by_actor(db, [user])).get(user.dam_actor_id)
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
    if authority_changed:
        # Content is the IAM authority, so an authority change re-writes the DAM
        # projection synchronously.  Revoking first keeps the fail-closed default
        # for a Workspace that does not sell DAM; the projection then puts the
        # binding back, which is what makes 素材资产域 reachable again without an
        # offline binding import.
        revoke_local_dam_binding(user)
        await sync_user_dam_access(db, user, dam_role=previous_dam_role)
    await db.commit()
    await db.refresh(user)
    dam_roles = await _dam_roles_by_actor(db, [user])
    return _account_response(user, dam_roles.get(user.dam_actor_id))


async def deactivate_account(db: AsyncSession, account_id: uuid.UUID, actor: User) -> AccountResponse:
    """Hard-delete a disposable account.

    The route is ``DELETE /admin/accounts/{id}`` and the acceptance contract
    requires the row to be gone afterwards (``GET`` 404, zero DB residual), so it
    must not degrade into a soft ``is_active=False``.  A disabled account is
    still re-enabled through ``PATCH``, which keeps that path available.

    Every foreign key that references ``public.users`` is ``ON DELETE SET NULL``
    (assistant threads, audit records, usage events, provider authorizations), so
    removing the row cannot orphan business history.  The DAM projection is
    removed explicitly first -- the ``dam`` schema is written through raw SQL and
    is outside the FK graph, so nothing else would clean it up.
    """
    user = await db.get(User, account_id)
    if not user:
        raise NotFoundError("User", str(account_id))
    _assert_account_scope(actor, user)
    if user.id == actor.id:
        raise AppError("ACCOUNT_SELF_DELETE", "Cannot delete your own account", 400)
    response = _account_response(user)
    await remove_dam_projection(db, user=user)
    await db.delete(user)
    await db.commit()
    return response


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


async def list_domain_grants(db: AsyncSession, workspace_id: uuid.UUID) -> list[DomainGrantResponse]:
    workspace = await db.get(Workspace, workspace_id)
    if not workspace:
        raise NotFoundError("Workspace", str(workspace_id))
    rows = (
        await db.execute(
            select(WorkspaceDomainGrant)
            .where(WorkspaceDomainGrant.workspace_id == workspace_id)
            .order_by(WorkspaceDomainGrant.domain.asc())
        )
    ).scalars().all()
    return [_domain_grant_response(row) for row in rows]


async def set_domain_grant(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    domain: str,
    enabled: bool,
    role_overrides: dict | None,
    actor: User,
) -> DomainGrantResponse:
    """Sell or withdraw one domain for a Workspace.

    Writes only the Workspace grant: withdrawing a domain must fail closed for
    every account in the Workspace (the per-request gate reads this row), so no
    per-account cleanup is needed here.
    """
    workspace = await db.get(Workspace, workspace_id)
    if not workspace:
        raise NotFoundError("Workspace", str(workspace_id))
    try:
        row = await upsert_domain_grant(
            db,
            workspace_id=workspace_id,
            domain=domain,
            enabled=enabled,
            role_overrides=role_overrides,
            actor_id=actor.id,
        )
    except ValueError as exc:
        raise AppError("DOMAIN_GRANT_INVALID", str(exc), 400) from exc
    await db.commit()
    await db.refresh(row)
    return _domain_grant_response(row)


def _domain_grant_response(row: WorkspaceDomainGrant) -> DomainGrantResponse:
    return DomainGrantResponse(
        workspace_id=row.workspace_id,
        domain=row.domain,
        enabled=row.enabled,
        role_overrides=dict(row.role_overrides or {}),
    )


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
    # ``get_provider_definition`` raises a bare ValueError for an unknown code;
    # left uncaught it surfaces as a 500 on an operator-facing route. An unknown
    # provider_code is bad input, so it becomes a 400 with the catalog as context.
    try:
        definition = get_provider_definition(data.provider_code)
    except ValueError as exc:
        raise AppError("PROVIDER_CODE_UNKNOWN", str(exc), 400) from exc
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
    workspace_id: uuid.UUID | None = None,
    capability: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[UsageEventResponse], int]:
    """List usage events, optionally scoped to one Workspace.

    ``count_stmt`` mirrors every filter applied to ``stmt`` so ``total`` always
    describes the filtered result set (spec: 总数 SHALL 与过滤后的结果集一致).
    """
    stmt = select(UsageEvent)
    count_stmt = select(func.count()).select_from(UsageEvent)
    if account_id:
        stmt = stmt.where(UsageEvent.account_id == account_id)
        count_stmt = count_stmt.where(UsageEvent.account_id == account_id)
    if workspace_id:
        stmt = stmt.where(UsageEvent.workspace_id == workspace_id)
        count_stmt = count_stmt.where(UsageEvent.workspace_id == workspace_id)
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
    workspace_id: uuid.UUID | None = None,
    capability: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ContentAuditRecordResponse], int]:
    """List content audit records, optionally scoped to one Workspace."""
    stmt = select(ContentAuditRecord)
    count_stmt = select(func.count()).select_from(ContentAuditRecord)
    if account_id:
        stmt = stmt.where(ContentAuditRecord.account_id == account_id)
        count_stmt = count_stmt.where(ContentAuditRecord.account_id == account_id)
    if workspace_id:
        stmt = stmt.where(ContentAuditRecord.workspace_id == workspace_id)
        count_stmt = count_stmt.where(ContentAuditRecord.workspace_id == workspace_id)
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
