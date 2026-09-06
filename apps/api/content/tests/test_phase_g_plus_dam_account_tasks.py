from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.application.platform_account_handoff_service import BrowserHandoffService
from app.application.platform_account_service import PlatformAccountService
from app.application.platform_account_task_service import (
    PlatformAccountTaskResult,
    PlatformAccountTaskRunner,
    PlatformAccountTaskService,
)
from app.api import platform_accounts as platform_accounts_api
from app.config import settings
from app.exceptions import ConflictError
from app.models.platform_account import PlatformAccount
from app.schemas.platform_account import PlatformAccountCreate, PlatformAccountTaskParams



def test_account_task_response_hides_stale_consumed_and_expired_handoffs():
    task_id = uuid4()
    account_id = uuid4()
    params = PlatformAccountTaskParams(
        workspace_id=uuid4(),
        platform_account_id=account_id,
        platform="wechat_official_account",
        action="login",
        requested_by_user_id=uuid4(),
    ).model_dump(mode="json")
    now = datetime.now(timezone.utc)
    task = SimpleNamespace(
        id=task_id,
        task_type="platform.account.login",
        status="completed",
        params=params,
        created_at=now,
        updated_at=now,
    )
    account = SimpleNamespace(
        id=account_id,
        last_error=None,
        last_verified_at=None,
        credential_meta={
            "last_task_run_id": str(task_id),
            "last_login_summary": "安全登录会话已准备",
            "browser_handoff": {
                "url": "/api/v1/platform-accounts/browser-handoff/open?token=fresh",
                "expires_at": (now + timedelta(minutes=10)).isoformat(),
            },
        },
    )

    assert platform_accounts_api._task_response(task, account).handoff_url.endswith("token=fresh")

    account.credential_meta["last_task_run_id"] = str(uuid4())
    assert platform_accounts_api._task_response(task, account).handoff_url is None
    account.credential_meta["last_task_run_id"] = str(task_id)
    task.params = {**params, "handoff_consumed_at": now.isoformat()}
    assert platform_accounts_api._task_response(task, account).handoff_url is None
    task.params = params
    account.credential_meta["browser_handoff"]["expires_at"] = (now - timedelta(seconds=1)).isoformat()
    assert platform_accounts_api._task_response(task, account).handoff_url is None


class StubPlatformAccountTaskRunner(PlatformAccountTaskRunner):
    async def run(self, *, action, account, task_run):
        if action == "login":
            return PlatformAccountTaskResult(
                ok=True,
                status_summary="测试登录入口已就绪",
                credential_meta={
                    "login_status": "handoff_ready",
                    "browser_profile_status": "login_opened",
                },
            )
        return PlatformAccountTaskResult(
            ok=True,
            status_summary="测试验证已完成",
                credential_meta={
                    "login_status": "verified",
                    "browser_profile_status": "verified",
                    "browser_profile": f"/profiles/{account.workspace_id}/{account.platform}/{account.id}",
                },
        )


async def test_injected_platform_account_verify_updates_last_verified_at_and_profile_meta():
    workspace_id = uuid4()
    account_id = uuid4()
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        credential_meta={},
        last_verified_at=None,
        last_error={"error_code": "OLD", "stage": "validate_account", "message": "old"},
    )
    params = PlatformAccountTaskParams(
        workspace_id=workspace_id,
        platform_account_id=account_id,
        platform="xiaohongshu",
        action="verify",
    )
    task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))

    class FakeSession:
        async def get(self, model, entity_id):
            if model is PlatformAccount and entity_id == account_id:
                return account
            return None

        async def flush(self):
            return None

    svc = PlatformAccountTaskService(FakeSession(), runner=StubPlatformAccountTaskRunner())
    await svc.handle_task(task)

    assert account.last_verified_at is not None
    assert account.last_error is None
    assert account.credential_meta["browser_profile"].endswith(str(account_id))
    assert account.credential_meta["browser_profile_status"] == "verified"


async def test_injected_platform_account_login_does_not_update_last_verified_at():
    workspace_id = uuid4()
    account_id = uuid4()
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        credential_meta={},
        last_verified_at=None,
        last_error=None,
    )
    params = PlatformAccountTaskParams(
        workspace_id=workspace_id,
        platform_account_id=account_id,
        platform="xiaohongshu",
        action="login",
    )
    task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))

    class FakeSession:
        async def get(self, model, entity_id):
            if model is PlatformAccount and entity_id == account_id:
                return account
            return None

        async def flush(self):
            return None

    svc = PlatformAccountTaskService(FakeSession(), runner=StubPlatformAccountTaskRunner())
    await svc.handle_task(task)

    assert account.last_verified_at is None
    assert account.credential_meta["login_status"] == "handoff_ready"
    assert account.credential_meta["browser_profile_status"] == "login_opened"


def test_browser_handoff_token_round_trips_without_credentials(monkeypatch):
    workspace_id = uuid4()
    account_id = uuid4()
    task_id = uuid4()
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
    )
    user_id = uuid4()
    task = SimpleNamespace(id=task_id, params={"requested_by_user_id": str(user_id)})
    monkeypatch.setattr(settings, "CONTENT_BROWSER_GATEWAY_ENABLED", True)
    monkeypatch.setattr(settings, "CONTENT_BROWSER_HANDOFF_TOKEN_TTL_SECONDS", 600)
    monkeypatch.setattr(settings, "CONTENT_BROWSER_SESSION_ABSOLUTE_SECONDS", 1800)
    monkeypatch.setattr(settings, "CONTENT_BROWSER_HANDOFF_SECRET", "test-handoff-secret")

    handoff = BrowserHandoffService().build_handoff(
        account=account,
        task_run=task,
        browser_profile="/profiles/xiaohongshu/main",
    )
    token = handoff["url"].split("token=", 1)[1]
    payload = BrowserHandoffService().validate(token)
    session_token = BrowserHandoffService().build_session_ticket(payload, session_id="account-session")
    session_payload = BrowserHandoffService().validate_session_ticket(session_token)

    assert handoff["url"].startswith("/api/v1/platform-accounts/browser-handoff/open?token=")
    assert payload["user_id"] == str(user_id)
    assert payload["workspace_id"] == str(workspace_id)
    assert payload["platform_account_id"] == str(account_id)
    assert payload["task_run_id"] == str(task_id)
    assert payload["browser_profile"] == "/profiles/xiaohongshu/main"
    assert payload["target_url"] == "https://creator.xiaohongshu.com/"
    assert payload["nonce"]
    assert "credentials" not in payload
    assert session_payload["platform_account_id"] == str(account_id)
    assert session_payload["session_id"] == "account-session"


def test_browser_handoff_has_no_public_runtime_redirect_surface():
    source = Path(platform_accounts_api.__file__).read_text(encoding="utf-8")

    assert "CONTENT_BROWSER_RUNTIME_PUBLIC_URL" not in source
    assert "content_browser_session" in source
    assert "browser-session/{task_run_id}/ws" in source


async def test_name_only_creation_assigns_internal_draft_profile_defaults():
    created_payload = {}
    workspace_id = uuid4()

    class FakeRepo:
        async def get_by_workspace_platform_name(self, workspace_id, platform, account_name):
            return None

        async def create(self, **payload):
            created_payload.update(payload)
            return SimpleNamespace(**payload)

    svc = PlatformAccountService(SimpleNamespace())
    svc.repo = FakeRepo()
    await svc.create_account(
        PlatformAccountCreate(
            platform="wechat_official_account",
            account_name="OA",
        ),
        workspace_id=workspace_id,
    )

    assert created_payload["workspace_id"] == workspace_id
    assert created_payload["auth_type"] == "browser_profile"
    assert created_payload["credentials"] is None
    assert created_payload["remote_account_id"] is None
    assert created_payload["permissions_json"]["allowed_modes"] == ["draft"]


async def test_platform_account_duplicate_name_is_business_conflict():
    workspace_id = uuid4()
    existing = SimpleNamespace(id=uuid4())

    class FakeRepo:
        async def get_by_workspace_platform_name(self, workspace_id_arg, platform, account_name):
            assert workspace_id_arg == workspace_id
            assert platform == "wechat_official_account"
            assert account_name == "OA"
            return existing

    svc = PlatformAccountService(SimpleNamespace())
    svc.repo = FakeRepo()

    with pytest.raises(ConflictError, match="同一平台已存在同名账号"):
        await svc.create_account(
            PlatformAccountCreate(
                platform="wechat_official_account",
                account_name=" OA ",
            ),
            workspace_id=workspace_id,
        )


def test_phase_g_plus_openapi_contains_new_contracts():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    paths = schema["paths"]
    schemas = schema["components"]["schemas"]

    assert "/api/v1/publish/jobs/{job_id}/dam-review" in paths
    assert "/api/v1/publish/callback" in paths
    assert "/api/v1/platform-accounts/{account_id}/login" in paths
    assert "/api/v1/platform-accounts/{account_id}/verify" in paths
    assert "/api/v1/platform-accounts/tasks/{task_run_id}" in paths
    assert "/api/v1/platform-accounts/browser-handoff/open" in paths
    assert "/api/v1/platform-accounts/browser-handoff/validate" not in paths
    assert "/api/v1/publishing-executors/capabilities" in paths
    capability_props = schemas["PublishingExecutorCapabilitiesResponse"]["properties"]
    assert "opencli_configured" in capability_props
    assert "browser_handoff_enabled" in capability_props
    assert "browser_runtime_configured" in capability_props
    assert "browser_gateway_enabled" in capability_props
    assert "browser_worker_ready" in capability_props
    assert "browser_runtime_url_configured" not in capability_props
    create_props = schemas["PlatformAccountCreate"]["properties"]
    assert set(create_props) == {"platform", "account_name"}
    assert schemas["PlatformAccountCreate"]["additionalProperties"] is False
    assert "DamReviewRef" not in schemas
    assert "DamReviewCallbackRequest" in schemas
    assert "DamLifecycleEventRequest" in schemas
    assert "DamIntegrationStatusResponse" in schemas
    assert "PlatformAccountTaskResponse" in schemas
    assert "PublishingExecutorCapabilitiesResponse" in schemas
    assert "/api/v1/content/platform-accounts" not in paths
    assert "/api/v1/content/publishing-executors/jobs" not in paths
