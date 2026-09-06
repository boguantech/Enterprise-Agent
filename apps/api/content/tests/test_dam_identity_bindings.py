from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.application.dam_identity_service import (
    DamBindingError,
    DamBindingResolver,
    import_dam_bindings,
)
from app.config import settings
from app.models.account_quota_policy import AccountQuotaPolicy
from app.models.content_audit_record import ContentAuditRecord
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.dam_integration import parse_dam_binding_manifest


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


def _manifest(
    *,
    user_id: UUID | None = None,
    workspace_id: UUID | None = None,
    dam_actor_id: UUID | None = None,
    dam_workspace_id: UUID | None = None,
    enabled: bool = True,
    extra_row: dict | None = None,
) -> bytes:
    rows = [
        {
            "local_user_id": str(user_id or uuid4()),
            "local_workspace_id": str(workspace_id or uuid4()),
            "dam_actor_id": str(dam_actor_id or uuid4()),
            "dam_workspace_id": str(dam_workspace_id or uuid4()),
            "enabled": enabled,
            "verified_at": "2026-07-30T00:00:00Z",
        }
    ]
    if extra_row:
        rows.append(extra_row)
    return json.dumps(
        {
            "schema_version": "content-dam-bindings.v1",
            "generated_at": "2026-07-30T00:00:00Z",
            "bindings": rows,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def test_manifest_parser_is_strict_and_hashes_exact_bytes() -> None:
    raw = _manifest()
    parsed = parse_dam_binding_manifest(raw)

    assert parsed.sha256 == hashlib.sha256(raw).hexdigest()
    assert parsed.manifest.generated_at.tzinfo is not None
    assert parsed.manifest.generated_at.utcoffset().total_seconds() == 0

    payload = json.loads(raw)
    payload["unexpected"] = True
    with pytest.raises(ValueError):
        parse_dam_binding_manifest(json.dumps(payload).encode())


def test_manifest_rejects_duplicate_local_or_remote_uuid() -> None:
    user_id = uuid4()
    workspace_id = uuid4()
    dam_actor_id = uuid4()
    dam_workspace_id = uuid4()
    duplicate = {
        "local_user_id": str(uuid4()),
        "local_workspace_id": str(uuid4()),
        "dam_actor_id": str(dam_actor_id),
        "dam_workspace_id": str(uuid4()),
        "enabled": True,
        "verified_at": "2026-07-30T00:00:00Z",
    }

    with pytest.raises(ValueError, match="duplicate dam_actor_id"):
        parse_dam_binding_manifest(
            _manifest(
                user_id=user_id,
                workspace_id=workspace_id,
                dam_actor_id=dam_actor_id,
                dam_workspace_id=dam_workspace_id,
                extra_row=duplicate,
            )
        )


@pytest.fixture
async def identity_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in (
            Workspace.__table__,
            AccountQuotaPolicy.__table__,
            User.__table__,
            ContentAuditRecord.__table__,
        ):
            await connection.run_sync(table.create)
    try:
        yield session_factory
    finally:
        await engine.dispose()


async def _seed_identity(session, *, global_admin_email: str = "ops@example.test"):
    workspace = Workspace(name="Workspace A", is_active=True)
    admin = User(
        email=global_admin_email,
        hashed_password="x",
        is_active=True,
        is_admin=True,
        content_role="super_admin",
        content_enabled=True,
    )
    user = User(
        email="editor@example.test",
        hashed_password="x",
        is_active=True,
        is_admin=False,
        content_role="content_user",
        content_enabled=True,
    )
    session.add_all([workspace, admin, user])
    await session.flush()
    user.workspace_id = workspace.id
    await session.flush()
    return admin, user, workspace


@pytest.mark.asyncio
async def test_dry_run_and_apply_are_atomic_audited_and_idempotent(
    identity_db,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "CONTENT_GLOBAL_ADMIN_EMAILS", "ops@example.test")
    async with identity_db() as session:
        admin, user, workspace = await _seed_identity(session)
        dam_actor_id = uuid4()
        dam_workspace_id = uuid4()
        raw = _manifest(
            user_id=user.id,
            workspace_id=workspace.id,
            dam_actor_id=dam_actor_id,
            dam_workspace_id=dam_workspace_id,
        )
        digest = hashlib.sha256(raw).hexdigest()

        dry_run = await import_dam_bindings(
            session,
            raw_manifest=raw,
            apply=False,
            expected_sha256=None,
            actor=admin,
        )
        assert dry_run.result == "validated"
        assert user.dam_actor_id is None
        assert workspace.dam_workspace_id is None

        applied = await import_dam_bindings(
            session,
            raw_manifest=raw,
            apply=True,
            expected_sha256=digest,
            actor=admin,
        )
        assert applied.result == "applied"
        assert user.dam_actor_id == dam_actor_id
        assert workspace.dam_workspace_id == dam_workspace_id

        replay = await import_dam_bindings(
            session,
            raw_manifest=raw,
            apply=True,
            expected_sha256=digest,
            actor=admin,
        )
        assert replay.result == "idempotent"
        assert replay.changed_count == 0

        audits = (
            await session.execute(
                select(ContentAuditRecord).order_by(ContentAuditRecord.created_at)
            )
        ).scalars().all()
        assert [record.status for record in audits] == [
            "validated",
            "applied",
            "idempotent",
        ]
        combined = " ".join(
            (record.request_summary or "") + (record.output_summary or "")
            for record in audits
        )
        assert "editor@example.test" not in combined
        assert str(user.id) not in combined
        assert str(dam_actor_id) not in combined


@pytest.mark.asyncio
async def test_hash_mismatch_and_partial_failure_write_no_bindings(
    identity_db,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "CONTENT_GLOBAL_ADMIN_EMAILS", "ops@example.test")
    async with identity_db() as session:
        admin, user, workspace = await _seed_identity(session)
        raw = _manifest(user_id=user.id, workspace_id=workspace.id)

        with pytest.raises(DamBindingError) as hash_error:
            await import_dam_bindings(
                session,
                raw_manifest=raw,
                apply=True,
                expected_sha256="0" * 64,
                actor=admin,
            )
        assert hash_error.value.code == "DAM_BINDING_MANIFEST_HASH_MISMATCH"
        assert user.dam_actor_id is None

        bad_second_row = {
            "local_user_id": str(uuid4()),
            "local_workspace_id": str(uuid4()),
            "dam_actor_id": str(uuid4()),
            "dam_workspace_id": str(uuid4()),
            "enabled": True,
            "verified_at": "2026-07-30T00:00:00Z",
        }
        two_rows = _manifest(
            user_id=user.id,
            workspace_id=workspace.id,
            extra_row=bad_second_row,
        )
        with pytest.raises(DamBindingError) as missing_error:
            await import_dam_bindings(
                session,
                raw_manifest=two_rows,
                apply=True,
                expected_sha256=hashlib.sha256(two_rows).hexdigest(),
                actor=admin,
            )
        assert missing_error.value.code == "DAM_BINDING_LOCAL_NOT_FOUND"
        assert user.dam_actor_id is None
        assert workspace.dam_workspace_id is None


@pytest.mark.asyncio
async def test_resolver_fails_closed_for_disabled_and_queued_then_revoked(
    identity_db,
    monkeypatch,
    caplog,
) -> None:
    monkeypatch.setattr(settings, "CONTENT_GLOBAL_ADMIN_EMAILS", "ops@example.test")
    async with identity_db() as session:
        admin, user, workspace = await _seed_identity(session)
        raw = _manifest(user_id=user.id, workspace_id=workspace.id)
        await import_dam_bindings(
            session,
            raw_manifest=raw,
            apply=True,
            expected_sha256=hashlib.sha256(raw).hexdigest(),
            actor=admin,
        )
        resolver = DamBindingResolver()
        binding = await resolver.resolve(
            session,
            local_user_id=user.id,
            local_workspace_id=workspace.id,
        )

        user.dam_binding_enabled = False
        await session.flush()
        with caplog.at_level(logging.WARNING, logger="app.adapters.dam_contract"):
            with pytest.raises(DamBindingError) as revoked:
                await resolver.resolve(
                    session,
                    local_user_id=user.id,
                    local_workspace_id=workspace.id,
                    observed_dam_actor_id=binding.dam_actor_id,
                    observed_dam_workspace_id=binding.dam_workspace_id,
                )
        assert revoked.value.code == "DAM_BINDING_DISABLED"
        record = next(
            record
            for record in reversed(caplog.records)
            if record.getMessage() == "dam_security_event"
        )
        assert record.event_type == "drift"
        assert record.result == "DAM_BINDING_DISABLED"
        rendered = f"{record.getMessage()} {record.__dict__}"
        assert str(user.id) not in rendered
        assert str(workspace.id) not in rendered


def test_identity_expand_migration_is_single_head_and_forward_fix_only() -> None:
    migration = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "dam3_content_dam_foundation.py"
    ).read_text(encoding="utf-8")

    assert 'down_revision = "dam2_nullable_compat_channel"' in migration
    assert "uq_users_dam_actor_id_not_null" in migration
    assert "uq_workspaces_dam_workspace_id_not_null" in migration
    assert "ck_users_dam_binding_enabled_verified" in migration
    assert "ck_workspaces_dam_binding_enabled_verified" in migration
    assert "expand-only" in migration
