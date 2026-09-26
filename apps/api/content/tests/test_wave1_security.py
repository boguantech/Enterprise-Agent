from __future__ import annotations

# Test bootstrap must select the isolated database and register SQLite's JSONB
# compiler before importing application modules.
# ruff: noqa: E402

import uuid
import os
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"

from app.application import admin_service
from app.config import Settings
from app.database import async_session_factory, engine
from app.exceptions import AppError
from app.main import _fastapi_app
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.models.llm_config import LLMConfig
from app.models.model_scene_config import ModelSceneConfig
from app.models.system_setting import SystemSetting
from app.libs.jwt_utils import create_access_token
from app.schemas.admin import AccountUpdateRequest
from app.schemas.setting import PredictionBusinessSettingsUpdate
from app.security_roles import content_access_enabled, is_super_admin, is_workspace_admin


def _user(*, role: str, enabled: bool = True, legacy_admin: bool = False) -> User:
    return User(
        email=f"{role}-{uuid.uuid4()}@example.test",
        hashed_password="x",
        is_active=True,
        is_admin=legacy_admin,
        content_role=role if enabled else "none",
    )


def test_explicit_role_contract_does_not_trust_legacy_is_admin() -> None:
    legacy = _user(role="content_user", legacy_admin=True)
    assert content_access_enabled(legacy)
    assert not is_workspace_admin(legacy)
    assert not is_super_admin(legacy)

    disabled_super = _user(role="super_admin", enabled=False, legacy_admin=True)
    assert not content_access_enabled(disabled_super)
    assert not is_super_admin(disabled_super)


@pytest.mark.parametrize(
    "field",
    [
        "provider_config_id",
        "provider_model",
        "api_key",
        "agent",
        "llm_mode",
        "pop_size",
        "lifecycle_days",
        "quota",
    ],
)
def test_public_prediction_settings_dto_has_only_two_business_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        PredictionBusinessSettingsUpdate(**{field: "forbidden"})


def test_openapi_removes_retired_settings_and_guest_contracts() -> None:
    schema = _fastapi_app.openapi()
    paths = set(schema["paths"])
    assert "/api/v1/auth/guest" not in paths
    assert "/api/v1/settings/version" not in paths
    assert "/api/v1/settings/logs" not in paths
    assert "/api/v1/settings/logs/export" not in paths
    assert "/api/v1/settings/oransim" not in paths
    assert "/api/v1/settings/oransim/env" not in paths
    health_source = (Path(__file__).parents[1] / "app" / "api" / "health.py").read_text(encoding="utf-8")
    assert "Depends(require_global_admin_user)" in health_source

    update_schema = schema["components"]["schemas"]["PredictionBusinessSettingsUpdate"]
    assert set(update_schema["properties"]) == {"persona_ai_enabled", "prediction_profile"}


@pytest.mark.asyncio
async def test_legacy_guest_cookie_is_rejected_and_expired_before_dispatch() -> None:
    transport = httpx.ASGITransport(app=_fastapi_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        client.cookies.set("od_guest", "legacy-token")
        response = await client.get("/api/v1/auth/setup-status")

    assert response.status_code == 401
    assert response.json() == {"detail": "Guest access has been removed"}
    assert "od_guest=" in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]


def test_environment_freezes_documentation_exposure() -> None:
    assert Settings(_env_file=None, ENVIRONMENT="development").api_docs_enabled is True
    assert Settings(_env_file=None, ENVIRONMENT="test").api_docs_enabled is True
    assert Settings(_env_file=None, ENVIRONMENT="production").api_docs_enabled is False
    assert _fastapi_app.docs_url == "/docs"
    assert _fastapi_app.redoc_url == "/redoc"
    assert _fastapi_app.openapi_url == "/openapi.json"


def test_unknown_environment_is_rejected_rather_than_silently_unguarded() -> None:
    """A typo must not fall through to the development branch.

    ``ENVIRONMENT=prodction`` used to match neither production nor test, so
    ``validate_runtime_security`` skipped every check while
    ``api_docs_enabled`` stayed true.
    """
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENVIRONMENT="prodction")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENVIRONMENT="")


def test_secret_key_has_no_published_default() -> None:
    """The old default WAS the value published in apps/api/content/.env.example."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, SECRET_KEY="change-me-in-production-use-a-long-random-string")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, SECRET_KEY="")
    assert Settings(_env_file=None, SECRET_KEY="a-real-generated-value").SECRET_KEY


def test_guest_cleanup_migration_is_irreversible_and_drops_storage() -> None:
    migration = Path(__file__).parents[1] / "alembic" / "versions" / "sec2_drop_guest_access.py"
    source = migration.read_text(encoding="utf-8")
    assert "DROP TABLE IF EXISTS guest_access" in source
    assert "create_table" not in source
    assert not (Path(__file__).parents[1] / "app" / "models" / "guest_access.py").exists()
    assert not (Path(__file__).parents[1] / "app" / "application" / "guest_access_service.py").exists()


@pytest.mark.asyncio
async def test_workspace_admin_account_scope_is_two_workspace_fail_closed() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Workspace.__table__.create)
        await connection.run_sync(User.__table__.create)

    try:
        async with session_factory() as db:
            workspace_a = Workspace(name="Workspace A", is_active=True)
            workspace_b = Workspace(name="Workspace B", is_active=True)
            db.add_all([workspace_a, workspace_b])
            await db.flush()
            admin_a = _user(role="workspace_admin")
            admin_a.workspace_id = workspace_a.id
            user_a = _user(role="content_user")
            user_a.workspace_id = workspace_a.id
            user_b = _user(role="content_user")
            user_b.workspace_id = workspace_b.id
            db.add_all([admin_a, user_a, user_b])
            await db.commit()

            visible = await admin_service.list_accounts(db, admin_a)
            assert {row.id for row in visible} == {str(admin_a.id), str(user_a.id)}

            with pytest.raises(AppError) as cross_workspace:
                await admin_service.update_account(
                    db,
                    user_b.id,
                    AccountUpdateRequest(content_role="workspace_admin"),
                    admin_a,
                )
            assert cross_workspace.value.status_code == 403

            with pytest.raises(AppError) as super_admin_grant:
                await admin_service.update_account(
                    db,
                    user_a.id,
                    AccountUpdateRequest(content_role="super_admin"),
                    admin_a,
                )
            assert super_admin_grant.value.status_code == 403
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_real_cookie_two_workspace_rbac_and_prediction_override_evidence() -> None:
    tables = [Workspace.__table__, User.__table__, WorkspaceDomainGrant.__table__, LLMConfig.__table__, ModelSceneConfig.__table__, SystemSetting.__table__]
    async with engine.begin() as connection:
        for table in tables:
            # This acceptance test may run against the migrated shared schema.
            # Never drop users/workspaces because newer foreign keys depend on
            # them; use isolated UUID fixtures and idempotent table creation.
            await connection.run_sync(table.create, checkfirst=True)

    async with async_session_factory() as db:
        workspace_a = Workspace(name="Cookie Workspace A", is_active=True)
        workspace_b = Workspace(name="Cookie Workspace B", is_active=True)
        db.add_all([workspace_a, workspace_b])
        await db.flush()

        # The Content domain gate fails closed, so both fixtures must actually
        # sell the Content domain.
        db.add_all(
            [
                WorkspaceDomainGrant(
                    workspace_id=workspace_a.id, domain="content", enabled=True, role_overrides={}
                ),
                WorkspaceDomainGrant(
                    workspace_id=workspace_b.id, domain="content", enabled=True, role_overrides={}
                ),
            ]
        )
        await db.flush()

        super_admin = _user(role="super_admin")
        super_admin.workspace_id = workspace_a.id
        workspace_admin = _user(role="workspace_admin")
        workspace_admin.workspace_id = workspace_a.id
        content_user = _user(role="content_user")
        content_user.workspace_id = workspace_a.id
        other_workspace_user = _user(role="content_user")
        other_workspace_user.workspace_id = workspace_b.id
        disabled_user = _user(role="content_user", enabled=False)
        disabled_user.workspace_id = workspace_a.id
        db.add_all([super_admin, workspace_admin, content_user, other_workspace_user, disabled_user])
        await db.commit()

        actor_rows = {
            "super": super_admin,
            "workspace": workspace_admin,
            "content": content_user,
            "disabled": disabled_user,
        }
        workspace_ids = {"a": str(workspace_a.id), "b": str(workspace_b.id)}

    transport = httpx.ASGITransport(app=_fastapi_app)
    clients: dict[str, httpx.AsyncClient] = {}
    try:
        for name, actor in actor_rows.items():
            clients[name] = httpx.AsyncClient(
                transport=transport,
                base_url="http://test",
                cookies={"od_access_token": create_access_token(str(actor.id), actor.email)},
            )

        workspace_accounts = await clients["workspace"].get("/api/v1/admin/accounts")
        assert workspace_accounts.status_code == 200
        assert {row["workspace_id"] for row in workspace_accounts.json()} == {workspace_ids["a"]}
        assert all(row["content_role"] != "super_admin" for row in workspace_accounts.json())

        assert (await clients["content"].get("/api/v1/admin/accounts")).status_code == 403
        assert (await clients["disabled"].get("/api/v1/admin/accounts")).status_code == 403
        assert (await clients["workspace"].get("/api/v1/settings/prediction-defaults")).status_code == 403
        assert (await clients["content"].get("/api/v1/settings/prediction-defaults")).status_code == 403

        update_a = await clients["super"].patch(
            f"/api/v1/workspaces/{workspace_ids['a']}/settings/prediction",
            headers={"X-Workspace-ID": workspace_ids["a"]},
            json={"persona_ai_enabled": True, "prediction_profile": "lightgbm_persona_accuracy"},
        )
        update_b = await clients["super"].patch(
            f"/api/v1/workspaces/{workspace_ids['b']}/settings/prediction",
            headers={"X-Workspace-ID": workspace_ids["b"]},
            json={"persona_ai_enabled": False, "prediction_profile": "lightgbm_fast"},
        )
        assert update_a.status_code == 200, update_a.text
        assert update_b.status_code == 200, update_b.text
        assert update_a.json()["effective"] != update_b.json()["effective"]
        assert set(update_a.json()["effective"]) == {"persona_ai_enabled", "prediction_profile"}

        forged = await clients["super"].get(
            f"/api/v1/workspaces/{workspace_ids['a']}/settings/prediction",
            headers={"X-Workspace-ID": workspace_ids["b"]},
        )
        assert forged.status_code == 403
    finally:
        for client in clients.values():
            await client.aclose()
        # The module-level in-memory aiosqlite engine owns a worker thread.
        # Dispose it explicitly so this real-cookie acceptance test cannot
        # leave pytest hanging after all HTTP assertions have completed.
        await engine.dispose()
