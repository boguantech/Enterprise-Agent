import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.application.platform_account_runtime import (
    BrowserRuntimeError,
    _allocate_slot,
    _interactive_lease_active,
    _owned_by_current_worker,
    _session_runtime_ready,
    _clear_stale_chromium_locks,
    account_profile_ref,
    browser_session_info,
    browser_account_runtime_status,
    ensure_browser_session,
    profile_session_ready,
    read_worker_runtime_readiness,
    novnc_assets_ready,
    session_vnc_password,
    worker_runtime_identity_ready,
)
from app.application.platform_account_task_service import _extract_platform_identity, _verify_commands_for_platform
from app.config import settings
from app.application.publishing_executor_service import (
    ExecutorResult,
    PublishingExecutorService,
    _new_draft_rows,
    _sanitize_manifest,
)
from app.schemas.platform_account import PlatformAccountCreate, PlatformAccountUpdate
from app.libs.access_log_security import SensitiveAccessLogFilter
from app.runtime_security import validate_runtime_security
from pydantic import ValidationError


def test_account_profile_ref_is_workspace_platform_account_scoped(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_PROFILE_ROOT", str(tmp_path))
    account = SimpleNamespace(workspace_id="workspace-1", platform="xiaohongshu", id="account-7")

    assert account_profile_ref(account) == str(tmp_path / "workspace-1" / "xiaohongshu" / "account-7")


def test_worker_readiness_requires_a_fresh_shared_heartbeat(monkeypatch, tmp_path):
    readiness_file = Path(tmp_path) / ".content-worker-readiness.json"
    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_READINESS_FILE", str(readiness_file))
    readiness_file.write_text(
        json.dumps(
            {
                "checked_at": time.time(),
                "worker_ready": True,
                "opencli_ready": True,
                "chromium_ready": True,
                "xvfb_ready": True,
                "x11vnc_ready": True,
            }
        ),
        encoding="utf-8",
    )

    assert read_worker_runtime_readiness()["worker_ready"] is True

    readiness_file.write_text(json.dumps({"checked_at": time.time() - 60}), encoding="utf-8")
    assert read_worker_runtime_readiness(max_age_seconds=20) == {}


def test_worker_readiness_rejects_legacy_heartbeat_without_instance_identity():
    assert worker_runtime_identity_ready({"worker_ready": True}) is False
    assert worker_runtime_identity_ready(
        {"worker_ready": True, "worker_id": "content-worker-browser", "worker_instance_id": "worker-1"}
    ) is True


def test_account_creation_runtime_gate_rejects_missing_current_worker_identity(monkeypatch, tmp_path):
    readiness_file = tmp_path / "readiness.json"
    readiness_file.write_text(json.dumps({"checked_at": time.time(), "worker_ready": True}), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_READINESS_FILE", str(readiness_file))
    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_ENABLED", True)
    ready, reason = browser_account_runtime_status()
    assert ready is False
    assert reason == "云端浏览器 worker 未运行当前版本"


def test_profile_session_ready_rejects_dead_account_session_despite_worker_heartbeat(monkeypatch, tmp_path):
    profile = Path(tmp_path) / "workspace-1" / "xiaohongshu" / "account-7"
    profile.mkdir(parents=True)
    (profile / ".content-browser-session.json").write_text(
        json.dumps({"session_id": "session-a", "vnc_port": 5901, "cdp_port": 9222, "profile": str(profile)}),
        encoding="utf-8",
    )
    readiness = Path(tmp_path) / ".content-worker-readiness.json"
    readiness.write_text(
        json.dumps({"checked_at": time.time(), "worker_ready": True}),
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_PROFILE_ROOT", str(tmp_path))
    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_READINESS_FILE", str(readiness))
    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_ENABLED", True)

    assert profile_session_ready(str(profile)) is False
    with pytest.raises(BrowserRuntimeError, match="会话已失效"):
        browser_session_info(str(profile))


def test_api_liveness_uses_docker_internal_cdp_relay(monkeypatch):
    monkeypatch.delenv("CONTENT_BROWSER_WORKER_INSTANCE_ID", raising=False)
    monkeypatch.setattr(
        "app.application.platform_account_runtime._remote_tcp_ready",
        lambda host, port: host == "content-worker" and port == 5901,
    )
    monkeypatch.setattr(
        "app.application.platform_account_runtime._remote_devtools_ready",
        lambda host, port, *, devtools_port: (
            host == "content-worker" and port == 9322 and devtools_port == 9222
        ),
    )
    monkeypatch.setattr(settings, "CONTENT_BROWSER_WORKER_HOST", "content-worker")

    assert _session_runtime_ready(
        {
            "session_id": "session-a",
            "worker_instance_id": "worker-a",
            "vnc_port": 5901,
            "cdp_port": 9222,
            "cdp_relay_port": 9322,
        },
        {"worker_ready": True, "worker_instance_id": "worker-a"},
    ) is True


def test_public_account_dtos_reject_internal_fields():
    with pytest.raises(ValidationError):
        PlatformAccountCreate.model_validate(
            {"platform": "xiaohongshu", "account_name": "品牌主账号", "auth_type": "cookie"}
        )
    with pytest.raises(ValidationError):
        PlatformAccountUpdate.model_validate({"account_name": "新名称", "last_error": {"message": "x"}})
    with pytest.raises(ValidationError):
        PlatformAccountCreate.model_validate({"platform": "wechat_channels", "account_name": "视频号"})


def test_browser_worker_has_deterministic_identity_for_idle_reaping():
    entrypoint = Path("scripts/browser-worker-entrypoint.sh").read_text(encoding="utf-8")
    assert "CONTENT_BROWSER_WORKER_ID" in entrypoint
    assert "task_worker_loop(worker_id=" in entrypoint
    assert "uuid.uuid4().hex" in entrypoint


def test_browser_runtime_uses_stable_dynamic_page_vnc_flags():
    source = (Path(__file__).parents[1] / "app" / "application" / "platform_account_runtime.py").read_text(
        encoding="utf-8"
    )
    api_source = (Path(__file__).parents[1] / "app" / "api" / "platform_accounts.py").read_text(
        encoding="utf-8"
    )
    assert '"-noxdamage"' in source
    assert '"-nowf"' in source
    assert "rfb.resizeSession=false" in api_source


def test_slot_reservations_prevent_duplicate_concurrent_allocation(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "CONTENT_BROWSER_MAX_SESSIONS", 4)
    first_slot, first_reservation = _allocate_slot(tmp_path, "session-a")
    second_slot, second_reservation = _allocate_slot(tmp_path, "session-b")
    try:
        assert first_slot == 0
        assert second_slot == 1
    finally:
        first_reservation.unlink(missing_ok=True)
        second_reservation.unlink(missing_ok=True)


def test_interactive_login_lease_blocks_verify_or_draft_session_reuse(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_PROFILE_ROOT", str(tmp_path))
    profile = tmp_path / "workspace" / "xiaohongshu" / "account"
    profile.mkdir(parents=True)
    session = {
        "session_id": "session-a",
        "interactive_task_run_id": "task-a",
        "interactive_expires_at": time.time() + 60,
    }
    (profile / ".content-browser-session.json").write_text(json.dumps(session), encoding="utf-8")

    assert _interactive_lease_active(session) is True
    with pytest.raises(BrowserRuntimeError, match="登录会话正在使用中"):
        ensure_browser_session(str(profile))


def test_worker_restart_does_not_adopt_another_instance_session(monkeypatch):
    monkeypatch.setenv("CONTENT_BROWSER_WORKER_INSTANCE_ID", "worker-new")
    assert _owned_by_current_worker({"worker_instance_id": "worker-old"}) is False
    assert _owned_by_current_worker({"worker_instance_id": "worker-new"}) is True


def test_new_worker_discards_old_instance_record_without_signalling_old_pids(monkeypatch, tmp_path):
    monkeypatch.setenv("CONTENT_BROWSER_WORKER_INSTANCE_ID", "worker-new")
    profile = tmp_path / "profile"
    profile.mkdir()
    session_file = profile / ".content-browser-session.json"
    session_file.write_text(
        json.dumps({"worker_instance_id": "worker-old", "chrome_pid": 999999}),
        encoding="utf-8",
    )
    from app.application.platform_account_runtime import stop_browser_session

    stop_browser_session(str(profile))
    assert session_file.exists() is False


def test_novnc_asset_readiness_checks_the_internal_static_service(monkeypatch):
    monkeypatch.setattr(settings, "CONTENT_BROWSER_NOVNC_ASSET_URL", "http://127.0.0.1:1")
    assert novnc_assets_ready() is False


def test_websocket_loop_continuously_revalidates_session_binding():
    source = (Path(__file__).parents[1] / "app" / "api" / "platform_accounts.py").read_text(encoding="utf-8")
    assert "last_binding_check" in source
    assert "_resolve_browser_session(" in source
    assert "time.monotonic() - last_binding_check >= 15" in source
    websocket_source = source.split('@router.websocket("/browser-session/{task_run_id}/ws")', 1)[1]
    assert "mark_browser_session_interactive(" in websocket_source
    finally_source = websocket_source.split("finally:", 1)[1].split("@router.get", 1)[0]
    assert 'params["browser_session_revoked_at"]' not in finally_source


@pytest.mark.parametrize("filename", ["nginx.conf", "nginx.dev.conf", "nginx.prod.conf"])
def test_nginx_access_logs_never_use_default_query_logging(filename):
    config = (Path(__file__).resolve().parents[4] / "docker" / "content" / filename).read_text(encoding="utf-8")
    access_lines = [line.strip() for line in config.splitlines() if line.strip().startswith("access_log ")]
    assert access_lines
    assert all(line.endswith(" content_safe;") or line == "access_log off;" for line in access_lines)


def test_session_password_is_stable_per_session_and_not_the_session_id(monkeypatch):
    monkeypatch.setattr(settings, "CONTENT_BROWSER_HANDOFF_SECRET", "test-secret")
    assert session_vnc_password("session-a") == session_vnc_password("session-a")
    assert session_vnc_password("session-a") != session_vnc_password("session-b")
    assert session_vnc_password("session-a") != "session-a"


def test_stale_chromium_profile_locks_are_removed_before_restart(tmp_path):
    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        (tmp_path / name).write_text("stale", encoding="utf-8")

    _clear_stale_chromium_locks(tmp_path)

    assert not any((tmp_path / name).exists() for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"))


def test_draft_attribution_requires_new_unique_title_time_and_state_match():
    created_at = datetime.now(timezone.utc).isoformat()
    payload = [
        {"id": "old", "title": "同名内容", "status": "draft", "created_at": created_at},
        {"id": "new", "title": "本次内容", "status": "draft", "created_at": created_at},
    ]
    rows = _new_draft_rows(
        payload,
        before_ids={"old"},
        id_keys=("id",),
        expected_title="本次内容",
        platform="xiaohongshu",
        created_after=datetime.now(timezone.utc) - timedelta(seconds=5),
        created_before=datetime.now(timezone.utc) + timedelta(seconds=5),
    )
    assert rows == [{"id": "new", "title": "本次内容", "status": "draft", "created_at": created_at}]


def test_draft_attribution_rejects_missing_time_or_non_draft_state():
    now = datetime.now(timezone.utc)
    payload = [
        {"id": "missing-time", "title": "本次内容", "status": "draft"},
        {"id": "published", "title": "本次内容", "status": "published", "created_at": now.isoformat()},
    ]
    rows = _new_draft_rows(
        payload,
        before_ids=set(),
        id_keys=("id",),
        expected_title="本次内容",
        platform="xiaohongshu",
        created_after=now - timedelta(seconds=5),
        created_before=now + timedelta(seconds=5),
    )
    assert rows == []


def test_manifest_redaction_covers_nested_string_secrets():
    value = _sanitize_manifest(
        {"raw": "Authorization: Bearer abc123 https://example.test?a=1&access_token=secret-token"}
    )
    assert "abc123" not in value["raw"]
    assert "secret-token" not in value["raw"]
    assert value["raw"].count("[REDACTED]") == 2


def test_access_log_filter_redacts_handoff_query_token():
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1", "GET", "/browser-handoff/open?token=signed-value", "1.1", 302),
        None,
    )

    assert SensitiveAccessLogFilter().filter(record) is True
    assert "signed-value" not in record.getMessage()
    assert "token=[REDACTED]" in record.getMessage()


def test_production_startup_rejects_legacy_fake_executor(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "DISABLE_AUTH", False)
    monkeypatch.setattr(settings, "SECRET_KEY", "production-test-secret-that-is-not-a-default")
    monkeypatch.setattr(settings, "APP_URL", "https://content.example.test")
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_FAKE", True)

    with pytest.raises(RuntimeError, match="CONTENT_EXECUTOR_FAKE"):
        validate_runtime_security()


def test_verify_commands_use_real_opencli_session_commands():
    xhs_commands = _verify_commands_for_platform("xiaohongshu")
    wechat_commands = _verify_commands_for_platform("wechat_official_account")

    assert [command[2] for command in xhs_commands or []] == ["login", "whoami", "creator-notes"]
    assert all("-f" in command and "json" in command for command in xhs_commands or [])
    assert all("--site-session" in command and "persistent" in command for command in xhs_commands or [])
    assert wechat_commands and wechat_commands[0][2:4] == ["drafts", "--limit"]
    assert "-f" in wechat_commands[0] and "json" in wechat_commands[0]


def test_weixin_drafts_adapter_reads_vue_edit_identity_and_platform_epoch():
    source = (
        Path(__file__).parents[1] / ".opencli" / "clis" / "weixin" / "drafts.js"
    ).read_text(encoding="utf-8")

    assert "card.__vue__" in source
    assert "editUrl" in source
    assert "create_time" in source
    assert "update_time" in source
    assert "status: id ? 'draft' : null" in source


def test_weixin_drafts_adapter_does_not_break_outer_evaluate_template():
    source = (
        Path(__file__).parents[1] / ".opencli" / "clis" / "weixin" / "drafts.js"
    ).read_text(encoding="utf-8")

    assert "safeUrl = `${parsed.pathname}${parsed.search}`" not in source


def test_weixin_draft_detail_does_not_return_session_query_values():
    source = (
        Path(__file__).parents[1] / ".opencli" / "clis" / "weixin" / "draft-detail.js"
    ).read_text(encoding="utf-8")

    assert "searchParams.delete('token')" in source
    assert "searchParams.delete('timestamp')" in source


def test_opencli_identity_parser_returns_only_safe_account_summary():
    assert _extract_platform_identity({"data": {"user": {"nickname": "品牌主账号"}}}) == "品牌主账号"
    assert _extract_platform_identity({"data": [{"title": "草稿标题"}]}) is None


@pytest.mark.asyncio
async def test_draft_result_without_remote_id_or_evidence_cannot_be_recorded_as_success():
    service = PublishingExecutorService(SimpleNamespace())
    service._record_failure_and_raise = AsyncMock(side_effect=RuntimeError("incomplete draft"))

    with pytest.raises(RuntimeError, match="incomplete draft"):
        await service._record_external_result(
            "job-1",
            platform="xiaohongshu",
            mode="draft",
            task_run_id="task-1",
            result=ExecutorResult(ok=True, status="draft_saved", remote_id="draft-1", evidence_refs=["evidence"]),
        )

    service._record_failure_and_raise.assert_awaited_once()
