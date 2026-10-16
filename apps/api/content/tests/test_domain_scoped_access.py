from __future__ import annotations

# Test bootstrap must select the isolated database and register SQLite's JSONB
# compiler before importing application modules.
# ruff: noqa: E402

import uuid
from datetime import datetime as dt
from datetime import timezone

import httpx
import pytest
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles

import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


from app.application import admin_service, auth_service
from app.application.dam_projection_service import resolve_dam_role
from app.application.domain_grant_service import content_access_granted
from app.database import async_session_factory, engine
from app.libs.jwt_utils import create_access_token
from app.main import _fastapi_app
from app.models.offer import Offer
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.schemas.admin import AccountUpdateRequest
from app.security_roles import CONTENT_ROLES, DAM_ROLES, default_dam_role

TABLES = [
    Workspace.__table__,
    User.__table__,
    WorkspaceDomainGrant.__table__,
]


async def _ensure_tables() -> None:
    async with engine.begin() as connection:
        for table in TABLES:
            await connection.run_sync(table.create, checkfirst=True)


class _Grant:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled


class _User:
    def __init__(self, role: str, workspace_id: uuid.UUID | None, active: bool = True) -> None:
        self.content_role = role
        self.workspace_id = workspace_id
        self.is_active = active


# --- 7.2 mapping function -------------------------------------------------


def test_default_dam_role_covers_the_three_content_roles() -> None:
    assert default_dam_role("super_admin") == "dam_admin"
    assert default_dam_role("workspace_admin") == "dam_admin"
    assert default_dam_role("content_user") == "dam_downloader"


def test_default_dam_role_does_not_project_a_non_content_identity() -> None:
    assert default_dam_role("none") is None


def test_resolve_dam_role_precedence_is_explicit_then_override_then_default() -> None:
    overrides = {"workspace_admin": "dam_operator"}
    # default applies when neither explicit nor override is present
    assert resolve_dam_role("content_user", role_overrides=overrides) == "dam_downloader"
    # override beats default
    assert resolve_dam_role("workspace_admin", role_overrides=overrides) == "dam_operator"
    # explicit beats override
    assert (
        resolve_dam_role("workspace_admin", explicit="dam_editor", role_overrides=overrides)
        == "dam_editor"
    )


def test_resolve_dam_role_rejects_pending_and_invalid_values() -> None:
    for bad in ("dam_pending", "dam_root", ""):
        with pytest.raises(ValueError):
            resolve_dam_role("none", explicit=bad)
    with pytest.raises(ValueError):
        resolve_dam_role("workspace_admin", role_overrides={"workspace_admin": "dam_pending"})


def test_dam_role_vocabulary_excludes_pending() -> None:
    assert "dam_pending" not in DAM_ROLES
    assert CONTENT_ROLES == frozenset({"super_admin", "workspace_admin", "content_user"})


# --- 7.1 gate semantics ---------------------------------------------------


@pytest.mark.asyncio
async def test_unsold_content_domain_is_fail_closed_for_every_role() -> None:
    workspace_id = uuid.uuid4()
    await _ensure_tables()
    # No grant row exists at all -> the domain is not sold.
    async with async_session_factory() as db:
        for role in ("super_admin", "workspace_admin", "content_user"):
            assert await content_access_granted(db, _User(role, workspace_id)) is False


@pytest.mark.asyncio
async def test_sold_content_domain_grants_access_only_to_real_content_roles() -> None:
    workspace_id = uuid.uuid4()
    async with engine.begin() as connection:
        for table in TABLES:
            await connection.run_sync(table.create, checkfirst=True)
    async with async_session_factory() as db:
        db.add(WorkspaceDomainGrant(workspace_id=workspace_id, domain="content", enabled=True))
        await db.commit()
        assert await content_access_granted(db, _User("content_user", workspace_id)) is True
        assert await content_access_granted(db, _User("super_admin", workspace_id)) is True
        # A 'none' identity never holds Content access, even on a sold domain.
        assert await content_access_granted(db, _User("none", workspace_id)) is False
        # An unbound identity has no domain to authorize against.
        assert await content_access_granted(db, _User("content_user", None)) is False


@pytest.mark.asyncio
async def test_disabled_content_domain_denies_even_the_administrator() -> None:
    workspace_id = uuid.uuid4()
    async with engine.begin() as connection:
        for table in TABLES:
            await connection.run_sync(table.create, checkfirst=True)
    async with async_session_factory() as db:
        db.add(WorkspaceDomainGrant(workspace_id=workspace_id, domain="content", enabled=False))
        await db.commit()
        assert await content_access_granted(db, _User("super_admin", workspace_id)) is False
        assert await content_access_granted(db, _User("workspace_admin", workspace_id)) is False


@pytest.mark.asyncio
async def test_http_request_is_rejected_when_the_workspace_does_not_sell_content() -> None:
    workspace_id = uuid.uuid4()
    async with engine.begin() as connection:
        for table in TABLES:
            await connection.run_sync(table.create, checkfirst=True)

    async with async_session_factory() as db:
        workspace = Workspace(name=f"Unsold {uuid.uuid4()}", is_active=True, id=workspace_id)
        db.add(workspace)
        db.add(WorkspaceDomainGrant(workspace_id=workspace_id, domain="content", enabled=False))
        user = User(
            email=f"unsold-{uuid.uuid4()}@example.test",
            hashed_password="x",
            is_active=True,
            content_role="workspace_admin",
            workspace_id=workspace_id,
        )
        db.add(user)
        await db.commit()
        token = create_access_token(str(user.id), user.email)

    transport = httpx.ASGITransport(app=_fastapi_app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies={"od_access_token": token}
    ) as client:
        response = await client.get("/api/v1/admin/accounts")
    # Fail-closed on the unsold domain, and *not* a 401 (the cookie is valid).
    assert response.status_code == 403, response.text


# --- 7.3 authority changes re-project instead of revoking -------------------


@pytest.mark.asyncio
async def test_authority_change_reprojects_dam_without_the_offline_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Moving an account must leave it DAM-reachable in the Workspace it moved to.

    Regression: every authority change (Workspace, role, active flag) used to
    only call ``revoke_local_dam_binding``.  Re-enabling was deferred to the
    audited offline binding import, so ``dam_binding_enabled`` stayed false, the
    素材资产域 group disappeared from the sidebar and ``/dam`` answered with a
    refusal.  Content is the IAM authority, so the projection is re-written
    synchronously instead.
    """
    async with engine.begin() as connection:
        for table in [*TABLES, Offer.__table__]:
            await connection.run_sync(table.create, checkfirst=True)

    source_id = uuid.uuid4()
    target_id = uuid.uuid4()
    actor_uuid = uuid.uuid4()
    projected: list[dict[str, object]] = []

    async def _record_projection(_db, *, user, workspace, dam_role) -> bool:
        # Stands in for the raw-SQL writer, which needs the PostgreSQL ``dam``
        # schema that the SQLite suite deliberately does not have.
        projected.append(
            {"user_id": user.id, "workspace_id": workspace.id, "dam_role": dam_role}
        )
        now = dt.now(timezone.utc)
        user.dam_actor_id = actor_uuid
        user.dam_binding_enabled = True
        user.dam_binding_verified_at = now
        workspace.dam_workspace_id = uuid.uuid4()
        workspace.dam_binding_enabled = True
        workspace.dam_binding_verified_at = now
        return True

    async def _existing_dam_role(_db, _rows) -> dict[uuid.UUID, str]:
        return {actor_uuid: "dam_operator"}

    monkeypatch.setattr(auth_service, "sync_dam_projection", _record_projection)
    monkeypatch.setattr(admin_service, "_dam_roles_by_actor", _existing_dam_role)

    async with async_session_factory() as db:
        db.add_all(
            [
                Workspace(id=source_id, name=f"Source {source_id}", is_active=True),
                Workspace(id=target_id, name=f"Target {target_id}", is_active=True),
            ]
        )
        for workspace_id in (source_id, target_id):
            db.add(WorkspaceDomainGrant(workspace_id=workspace_id, domain="dam", enabled=True))
        reviewer = User(
            email=f"reviewer-{uuid.uuid4()}@example.test",
            hashed_password="x",
            is_active=True,
            content_role="super_admin",
            workspace_id=target_id,
        )
        moved = User(
            email=f"moved-{uuid.uuid4()}@example.test",
            hashed_password="x",
            is_active=True,
            content_role="workspace_admin",
            workspace_id=source_id,
            dam_actor_id=actor_uuid,
            dam_binding_enabled=True,
            dam_binding_verified_at=dt.now(timezone.utc),
        )
        db.add_all([reviewer, moved])
        await db.commit()

        response = await admin_service.update_account(
            db, moved.id, AccountUpdateRequest(workspace_id=str(target_id)), reviewer
        )

        assert projected == [
            {"user_id": moved.id, "workspace_id": target_id, "dam_role": "dam_operator"}
        ]
        assert moved.dam_binding_enabled is True
        assert response.dam_binding_status == "verified"
