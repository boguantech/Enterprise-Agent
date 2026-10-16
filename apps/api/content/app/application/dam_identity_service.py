from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import noload
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.dam_contract import log_dam_security_event
from app.application.account_context_service import is_global_admin_account
from app.application.quota_service import create_content_audit_record
from app.exceptions import AppError
from app.models.user import User
from app.models.workspace import Workspace
from app.application.domain_grant_service import get_domain_grant
from app.security_roles import default_dam_role
from app.schemas.dam_integration import (
    DAM_BINDING_MANIFEST_VERSION,
    DamActorBinding,
    DamBindingImportResult,
    DamBindingManifest,
    DamBindingManifestRow,
    ParsedDamBindingManifest,
    parse_dam_binding_manifest,
)


class DamBindingError(AppError):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(code=code, message=message, status_code=status_code)


@dataclass(frozen=True)
class _ValidatedBindingRow:
    manifest_row: DamBindingManifestRow
    user: User
    workspace: Workspace
    exact_replay: bool


def _safe_summary(
    *,
    row_count: int,
    mode: str,
    result: str,
    error_code: str | None = None,
) -> str:
    return json.dumps(
        {
            "schema_version": DAM_BINDING_MANIFEST_VERSION,
            "row_count": row_count,
            "mode": mode,
            "result": result,
            "error_code": error_code,
        },
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )


async def _audit_import(
    db: AsyncSession,
    *,
    actor: User | None,
    row_count: int,
    mode: str,
    result: str,
    error_code: str | None = None,
    changed_count: int = 0,
    idempotent_count: int = 0,
    disabled_count: int = 0,
) -> None:
    await create_content_audit_record(
        db,
        user=actor,
        workspace_id=None,
        capability="dam_integration",
        object_type="dam_binding_import",
        status=result,
        request_summary=_safe_summary(
            row_count=row_count,
            mode=mode,
            result=result,
            error_code=error_code,
        ),
        output_summary=json.dumps(
            {
                "changed_count": changed_count,
                "disabled_count": disabled_count,
                "idempotent_count": idempotent_count,
                "result": result,
            },
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
        ),
    )


def _same_timestamp(left, right) -> bool:
    return left is not None and right is not None and left == right


async def _validate_manifest_rows(
    db: AsyncSession,
    manifest: DamBindingManifest,
) -> list[_ValidatedBindingRow]:
    local_user_ids = [row.local_user_id for row in manifest.bindings]
    local_workspace_ids = [row.local_workspace_id for row in manifest.bindings]
    dam_actor_ids = [row.dam_actor_id for row in manifest.bindings]
    dam_workspace_ids = [row.dam_workspace_id for row in manifest.bindings]

    users = {
        user.id: user
        for user in (
            await db.execute(select(User).where(User.id.in_(local_user_ids)))
        ).scalars()
    }
    workspaces = {
        workspace.id: workspace
        for workspace in (
            await db.execute(
                select(Workspace)
                .options(noload(Workspace.offers))
                .where(Workspace.id.in_(local_workspace_ids))
            )
        ).scalars()
    }
    actor_owners = {
        user.dam_actor_id: user.id
        for user in (
            await db.execute(select(User).where(User.dam_actor_id.in_(dam_actor_ids)))
        ).scalars()
        if user.dam_actor_id is not None
    }
    workspace_owners = {
        workspace.dam_workspace_id: workspace.id
        for workspace in (
            await db.execute(
                select(Workspace)
                .options(noload(Workspace.offers))
                .where(Workspace.dam_workspace_id.in_(dam_workspace_ids))
            )
        ).scalars()
        if workspace.dam_workspace_id is not None
    }

    validated: list[_ValidatedBindingRow] = []
    for row in manifest.bindings:
        user = users.get(row.local_user_id)
        workspace = workspaces.get(row.local_workspace_id)
        if user is None or workspace is None:
            raise DamBindingError("DAM_BINDING_LOCAL_NOT_FOUND", "Local binding target was not found", 404)
        if not user.is_active or not workspace.is_active:
            raise DamBindingError("DAM_BINDING_LOCAL_INACTIVE", "Local binding target is inactive")
        if user.workspace_id != workspace.id and user.content_role != "super_admin":
            raise DamBindingError(
                "DAM_BINDING_WORKSPACE_MISMATCH",
                "User does not belong to the manifest Workspace",
                403,
            )
        if row.enabled and row.verified_at is None:
            raise DamBindingError(
                "DAM_BINDING_UNVERIFIED",
                "Enabled binding requires verified_at",
            )
        if user.dam_actor_id is not None and user.dam_actor_id != row.dam_actor_id:
            raise DamBindingError("DAM_BINDING_REBIND_CONFLICT", "User already has another DAM Actor")
        if (
            workspace.dam_workspace_id is not None
            and workspace.dam_workspace_id != row.dam_workspace_id
        ):
            raise DamBindingError(
                "DAM_BINDING_REBIND_CONFLICT",
                "Workspace already has another DAM Workspace",
            )
        if actor_owners.get(row.dam_actor_id) not in (None, user.id):
            raise DamBindingError("DAM_BINDING_REMOTE_CONFLICT", "DAM Actor is already bound")
        if workspace_owners.get(row.dam_workspace_id) not in (None, workspace.id):
            raise DamBindingError("DAM_BINDING_REMOTE_CONFLICT", "DAM Workspace is already bound")

        exact_replay = (
            user.dam_actor_id == row.dam_actor_id
            and workspace.dam_workspace_id == row.dam_workspace_id
            and user.dam_binding_enabled == row.enabled
            and workspace.dam_binding_enabled == row.enabled
            and _same_timestamp(user.dam_binding_verified_at, row.verified_at)
            and _same_timestamp(workspace.dam_binding_verified_at, row.verified_at)
        )
        validated.append(
            _ValidatedBindingRow(
                manifest_row=row,
                user=user,
                workspace=workspace,
                exact_replay=exact_replay,
            )
        )
    return validated


async def import_dam_bindings(
    db: AsyncSession,
    *,
    raw_manifest: bytes,
    apply: bool,
    actor: User | None,
) -> DamBindingImportResult:
    mode = "apply" if apply else "dry-run"
    parsed: ParsedDamBindingManifest | None = None
    try:
        parsed = parse_dam_binding_manifest(raw_manifest)
        if apply:
            if not is_global_admin_account(actor):
                raise DamBindingError(
                    "DAM_BINDING_IMPORT_FORBIDDEN",
                    "Apply requires an active global-admin actor",
                    403,
                )
        rows = await _validate_manifest_rows(db, parsed.manifest)
        for row in rows:
            if row.user.content_role == "none" or row.user.dam_actor_id is not None:
                continue
    except (ValidationError, ValueError) as exc:
        await _audit_import(
            db,
            actor=actor,
            row_count=0,
            mode=mode,
            result="rejected",
            error_code="DAM_BINDING_MANIFEST_INVALID",
        )
        raise DamBindingError(
            "DAM_BINDING_MANIFEST_INVALID",
            "Binding manifest failed strict validation",
            422,
        ) from exc
    except DamBindingError as exc:
        await _audit_import(
            db,
            actor=actor,
            row_count=len(parsed.manifest.bindings) if parsed else 0,
            mode=mode,
            result="rejected",
            error_code=exc.code,
        )
        raise

    idempotent_count = sum(row.exact_replay for row in rows)
    changed_count = len(rows) - idempotent_count
    disabled_count = sum(not row.manifest_row.enabled for row in rows)
    result = "validated"
    if apply:
        if changed_count == 0:
            result = "idempotent"
        else:
            try:
                async with db.begin_nested():
                    for validated in rows:
                        if validated.exact_replay:
                            continue
                        row = validated.manifest_row
                        validated.user.dam_actor_id = row.dam_actor_id
                        validated.user.dam_binding_enabled = row.enabled
                        validated.user.dam_binding_verified_at = row.verified_at
                        validated.workspace.dam_workspace_id = row.dam_workspace_id
                        validated.workspace.dam_binding_enabled = row.enabled
                        validated.workspace.dam_binding_verified_at = row.verified_at
                    await db.flush()
            except IntegrityError as exc:
                await _audit_import(
                    db,
                    actor=actor,
                    row_count=len(rows),
                    mode=mode,
                    result="rejected",
                    error_code="DAM_BINDING_DATABASE_CONFLICT",
                )
                raise DamBindingError(
                    "DAM_BINDING_DATABASE_CONFLICT",
                    "Binding conflicts with a concurrent database change",
                ) from exc
            result = "applied"

    await _audit_import(
        db,
        actor=actor,
        row_count=len(rows),
        mode=mode,
        result=result,
        changed_count=changed_count,
        idempotent_count=idempotent_count,
        disabled_count=disabled_count,
    )
    return DamBindingImportResult(
        mode=mode,
        result=result,
        row_count=len(rows),
        changed_count=changed_count,
        idempotent_count=idempotent_count,
        disabled_count=disabled_count,
    )


class DamBindingResolver:
    async def resolve(
        self,
        db: AsyncSession,
        *,
        local_user_id: uuid.UUID,
        local_workspace_id: uuid.UUID,
        observed_dam_actor_id: uuid.UUID | None = None,
        observed_dam_workspace_id: uuid.UUID | None = None,
    ) -> DamActorBinding:
        user = await db.get(User, local_user_id)
        workspace = (
            await db.execute(
                select(Workspace)
                .options(noload(Workspace.offers))
                .where(Workspace.id == local_workspace_id)
            )
        ).scalar_one_or_none()
        if user is None or workspace is None:
            raise DamBindingError("DAM_BINDING_UNBOUND", "DAM binding is not configured", 403)
        if not user.is_active or not workspace.is_active:
            raise DamBindingError("DAM_BINDING_INACTIVE", "DAM binding owner is inactive", 403)
        if user.workspace_id != workspace.id and user.content_role != "super_admin":
            raise DamBindingError(
                "DAM_BINDING_WORKSPACE_MISMATCH",
                "User and Workspace binding do not match",
                403,
            )
        if user.dam_actor_id is None or workspace.dam_workspace_id is None:
            raise DamBindingError("DAM_BINDING_UNBOUND", "DAM binding is not configured", 403)
        if (
            user.dam_binding_verified_at is None
            or workspace.dam_binding_verified_at is None
        ):
            raise DamBindingError("DAM_BINDING_UNVERIFIED", "DAM binding is not verified", 403)
        if not user.dam_binding_enabled or not workspace.dam_binding_enabled:
            if observed_dam_actor_id is not None or observed_dam_workspace_id is not None:
                log_dam_security_event(
                    event_type="drift",
                    operation="binding.resolve",
                    result="DAM_BINDING_DISABLED",
                    workspace_id=local_workspace_id,
                )
            raise DamBindingError("DAM_BINDING_DISABLED", "DAM binding is disabled", 403)
        if observed_dam_actor_id is not None and observed_dam_actor_id != user.dam_actor_id:
            log_dam_security_event(
                event_type="drift",
                operation="binding.resolve",
                result="DAM_BINDING_DRIFTED",
                workspace_id=local_workspace_id,
            )
            raise DamBindingError("DAM_BINDING_DRIFTED", "DAM Actor binding changed after queueing", 409)
        if (
            observed_dam_workspace_id is not None
            and observed_dam_workspace_id != workspace.dam_workspace_id
        ):
            log_dam_security_event(
                event_type="drift",
                operation="binding.resolve",
                result="DAM_BINDING_DRIFTED",
                workspace_id=local_workspace_id,
            )
            raise DamBindingError(
                "DAM_BINDING_DRIFTED",
                "DAM Workspace binding changed after queueing",
                409,
            )
        return DamActorBinding(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            dam_actor_id=user.dam_actor_id,
            dam_workspace_id=workspace.dam_workspace_id,
            verified_at=min(
                user.dam_binding_verified_at,
                workspace.dam_binding_verified_at,
            ),
        )


dam_binding_resolver = DamBindingResolver()


def revoke_local_dam_binding(owner: User | Workspace) -> bool:
    """Fail closed when Content IAM authority changes.

    This is only the fail-closed default: callers that keep the identity
    DAM-eligible re-project it synchronously right afterwards
    (``auth_service.sync_user_dam_access``), so re-enabling never requires the
    audited binding import to be replayed.  Management routes still never write
    DAM IAM over HTTP.
    """
    if not owner.dam_binding_enabled and owner.dam_binding_verified_at is None:
        return False
    owner.dam_binding_enabled = False
    owner.dam_binding_verified_at = None
    return True
