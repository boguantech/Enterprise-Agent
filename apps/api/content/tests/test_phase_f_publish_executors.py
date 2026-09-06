from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from app.application.publishing_service import PublishingService
from app.exceptions import ConflictError, register_exception_handlers
from app.schemas.publishing_executor import (
    ContentPerformanceMetrics,
    ExternalExecutionRef,
    PublishExecutionTaskParams,
    PublishLastError,
)

os.environ["DATABASE_URL"] = "postgresql+asyncpg://content:content@127.0.0.1:55443/content"


def test_phase_f_pydantic_schemas_lock_remote_id_error_and_content_performance():
    now = datetime.now(timezone.utc)

    with pytest.raises(ValidationError):
        ExternalExecutionRef(
            platform="xiaohongshu",
            mode="direct",
            status="completed",
            executed_at=now,
        )

    error = PublishLastError(
        error_code="REMOTE_ID_NOT_FOUND",
        stage="fetch_artifact",
        message="publish marker found but stable remote id was not captured",
        debug_refs=["s3://debug/worker.log"],
        retryable=True,
        failed_at=now,
    )
    assert error.error_code == "REMOTE_ID_NOT_FOUND"

    with pytest.raises(ValidationError):
        ContentPerformanceMetrics(
            snapshot_at=now,
            source="external:xiaohongshu",
            recorded_at=now,
        )

    metrics = ContentPerformanceMetrics(
        views=100,
        likes=8,
        snapshot_at=now,
        source="external:xiaohongshu",
        recorded_at=now,
    )
    assert metrics.views == 100


async def test_submit_external_execution_task_builds_task_run_params_and_validates_mode(monkeypatch):
    workspace_id = uuid4()
    job_id = uuid4()
    creation_id = uuid4()
    account_id = uuid4()
    creation = SimpleNamespace(
        id=creation_id,
        workspace_id=workspace_id,
        title="XHS title",
        content="body",
        content_type="article",
        tags=["tag"],
        cover_image_url="https://example.test/cover.png",
        structured_content=None,
        source_app="article",
        source_note=None,
    )
    job = SimpleNamespace(
        id=job_id,
        workspace_id=workspace_id,
        creation_id=creation_id,
        approval_status="confirmed",
        remote_refs={},
        payload_snapshot={
            "creation_id": str(creation_id),
            "workspace_id": str(workspace_id),
            "title": "XHS title",
            "content": "body",
            "content_type": "article",
            "tags": ["tag"],
            "cover_image_url": "https://example.test/cover.png",
            "structured_content": {},
            "source_app": "article",
            "source_note": None,
        },
        last_error={"message": "stale failure"},
    )
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
        permissions_json={"allowed_modes": ["draft"], "remote_id_required": True},
    )
    captured: dict[str, object] = {}

    class FakeSession:
        async def get(self, model, entity_id):
            if model.__name__ == "Creation" and entity_id == creation_id:
                return creation
            return None

    async def fake_enqueue_task(_session, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(id=uuid4(), status="pending", params=kwargs["params"])

    monkeypatch.setattr("app.application.task_service.enqueue_task", fake_enqueue_task)
    svc = PublishingService(FakeSession())

    account.last_verified_at = datetime.now(timezone.utc) - timedelta(hours=25)
    with pytest.raises(ConflictError, match="验证已过期"):
        await svc.submit_external_execution_task(job=job, platform_account=account, mode="draft")
    account.last_verified_at = datetime.now(timezone.utc)

    with pytest.raises(ConflictError):
        await svc.submit_external_execution_task(job=job, platform_account=account, mode="direct")

    task = await svc.submit_external_execution_task(job=job, platform_account=account, mode="draft")
    params = PublishExecutionTaskParams.model_validate(task.params)

    assert captured["task_type"] == "publish.external.execute"
    assert captured["entity_type"] == "publish_job"
    assert captured["entity_id"] == job_id
    assert params.workspace_id == workspace_id
    assert params.publishing_job_id == job_id
    assert params.platform_account_id == account_id
    assert params.platform == "xiaohongshu"
    assert params.executor_key == "opencli.xiaohongshu.publish"
    assert params.remote_id_required is True
    assert params.creation_snapshot.title == "XHS title"
    assert params.platform_payload is not None
    assert params.platform_payload.creation_kind == "article"
    assert params.platform_payload.creation_type == "article"
    assert params.assets[0].role == "cover"
    submitted = ExternalExecutionRef.model_validate(job.remote_refs["external_execution"])
    assert submitted.status == "submitted"
    assert submitted.task_run_id == task.id
    assert submitted.remote_id is None
    assert submitted.evidence_refs == []
    assert job.last_error is None

    scheduled_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    captured.clear()
    with pytest.raises(ConflictError, match="一次草稿写入"):
        await svc.submit_external_execution_task(
            job=job,
            platform_account=account,
            mode="draft",
            scheduled_at=scheduled_at,
        )
    assert captured == {}


async def test_missing_remote_id_writes_last_error_without_success_summary():
    job = SimpleNamespace(id=uuid4(), remote_refs={}, last_error=None)

    class FakeSession:
        async def flush(self):
            return None

    svc = PublishingService(FakeSession())
    svc.get_job = AsyncMock(return_value=job)
    svc._refresh_compat_fields = AsyncMock()

    await svc.record_external_execution_success(
        job.id,
        {
            "platform": "xiaohongshu",
            "mode": "direct",
            "status": "completed",
            "status_summary": "publish marker found",
            "evidence_refs": ["s3://evidence/screen.png"],
        },
    )

    assert "external_execution" not in job.remote_refs
    assert job.last_error["error_code"] == "REMOTE_ID_NOT_FOUND"
    assert job.last_error["stage"] == "fetch_artifact"


async def test_external_execution_failure_preserves_task_ledger_without_success_evidence():
    task_run_id = uuid4()
    failed_at = datetime.now(timezone.utc)
    job = SimpleNamespace(
        id=uuid4(),
        remote_refs={
            "external_execution": ExternalExecutionRef(
                platform="xiaohongshu",
                mode="draft",
                task_run_id=task_run_id,
                status="submitted",
                status_summary="草稿任务已提交",
                evidence_refs=[],
                executed_at=failed_at,
            ).model_dump(mode="json")
        },
        last_error=None,
    )

    class FakeSession:
        async def flush(self):
            return None

    svc = PublishingService(FakeSession())
    svc.get_job = AsyncMock(return_value=job)
    svc._refresh_compat_fields = AsyncMock()

    await svc.record_external_execution_failure(
        job.id,
        PublishLastError(
            error_code="DRAFT_NOT_OBSERVED",
            stage="execute",
            message="平台未在限定时间内返回本次新建草稿",
            debug_refs=[],
            retryable=False,
            failed_at=failed_at,
        ),
    )

    failed = ExternalExecutionRef.model_validate(job.remote_refs["external_execution"])
    assert failed.status == "failed"
    assert failed.task_run_id == task_run_id
    assert failed.remote_id is None
    assert failed.evidence_refs == []
    assert job.last_error["error_code"] == "DRAFT_NOT_OBSERVED"


async def test_content_performance_merge_preserves_roi_fields():
    job = SimpleNamespace(
        id=uuid4(),
        remote_refs={"actual_metrics": {"cost": 500, "revenue": 1200, "conversions": 24}},
    )

    class FakeSession:
        async def flush(self):
            return None

    svc = PublishingService(FakeSession())
    svc.get_job = AsyncMock(return_value=job)

    await svc.merge_content_performance_metrics(
        job.id,
        {
            "views": 1000,
            "likes": 90,
            "snapshot_at": "2026-07-02T00:00:00Z",
            "source": "external:xiaohongshu",
            "recorded_at": "2026-07-02T00:05:00Z",
        },
    )

    actual_metrics = job.remote_refs["actual_metrics"]
    assert actual_metrics["cost"] == 500
    assert actual_metrics["revenue"] == 1200
    assert actual_metrics["conversions"] == 24
    assert actual_metrics["content_performance"]["views"] == 1000


async def test_platform_accounts_api_masks_credentials_and_enforces_workspace(monkeypatch):
    from app.api import platform_accounts as platform_api

    workspace_id = uuid4()
    other_workspace_id = uuid4()
    account_id = uuid4()
    now = datetime.now(timezone.utc)
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        account_name="brand xhs",
        remote_account_id="xhs-user",
        auth_type="browser_profile",
        credentials={"cookie": "secret-cookie", "profile": "chrome-profile"},
        credential_meta={"browser_profile": "Default"},
        permissions_json={"allowed_modes": ["direct"], "can_read_metrics": True, "remote_id_required": True},
        is_active=True,
        last_verified_at=None,
        last_error=None,
        created_at=now,
        updated_at=now,
    )
    current_user = SimpleNamespace(id=uuid4(), is_active=True, is_admin=False, workspace_id=workspace_id)

    class FakePlatformAccountService:
        def __init__(self, _db):
            pass

        async def list_accounts(self, scoped_workspace_id, *, platform=None, is_active=None):
            assert scoped_workspace_id == workspace_id
            return [account]

        async def get_account(self, requested_account_id):
            assert requested_account_id == account_id
            return account

    async def fake_get_request_user(_db, _request):
        return current_user

    async def fake_enforce_request_workspace_id(_db, request, requested_workspace_id):
        header_workspace_id = request.headers.get("x-workspace-id")
        if header_workspace_id and header_workspace_id != str(current_user.workspace_id):
            raise HTTPException(status_code=403, detail="Resource not accessible for this account")
        if requested_workspace_id != current_user.workspace_id:
            raise HTTPException(status_code=403, detail="Resource not accessible for this account")
        return current_user.workspace_id

    class FakeDB:
        pass

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(platform_api.router, prefix="/api/v1")
    app.dependency_overrides[platform_api.get_db] = lambda: FakeDB()
    monkeypatch.setattr(platform_api, "PlatformAccountService", FakePlatformAccountService)
    monkeypatch.setattr(platform_api, "get_request_user", fake_get_request_user)
    monkeypatch.setattr(platform_api, "enforce_request_workspace_id", fake_enforce_request_workspace_id)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/api/v1/platform-accounts?workspace_id={workspace_id}")
        assert response.status_code == 200
        payload = response.json()[0]
        assert "credentials" not in payload
        assert "has_credentials" not in payload
        assert "credential_keys" not in payload
        assert "credential_meta" not in payload
        assert "remote_account_id" not in payload
        assert "auth_type" not in payload

        forbidden = await client.get(f"/api/v1/platform-accounts/{account_id}", headers={"x-workspace-id": str(other_workspace_id)})
        assert forbidden.status_code == 403


async def test_executor_api_submits_control_plane_task_without_real_send(monkeypatch):
    from app.api import publishing_executors as executor_api

    workspace_id = uuid4()
    user_id = uuid4()
    job_id = uuid4()
    account_id = uuid4()
    task_id = uuid4()
    now = datetime.now(timezone.utc)
    job = SimpleNamespace(
        id=job_id,
        workspace_id=workspace_id,
        creation_id=uuid4(),
        approval_status="confirmed",
        remote_refs={},
        last_error=None,
    )
    account = SimpleNamespace(id=account_id, workspace_id=workspace_id, platform="xiaohongshu", is_active=True)
    params = {
        "schema_version": "content.publish.external.v1",
        "workspace_id": str(workspace_id),
        "publishing_job_id": str(job_id),
        "creation_id": str(job.creation_id),
        "platform_account_id": str(account_id),
        "platform": "xiaohongshu",
        "mode": "direct",
        "executor_key": "opencli.xiaohongshu.publish",
        "creation_snapshot": {"id": str(job.creation_id), "title": "T"},
        "assets": [],
        "remote_id_required": True,
        "requested_by_user_id": str(user_id),
    }
    task = SimpleNamespace(id=task_id, status="pending", params=params, created_at=now, updated_at=now)

    class FakePublishingService:
        def __init__(self, _db):
            pass

        async def get_job(self, requested_job_id):
            assert requested_job_id == job_id
            return job

        async def submit_external_execution_task(self, **kwargs):
            assert kwargs["job"] is job
            assert kwargs["platform_account"] is account
            assert kwargs["mode"] == "direct"
            assert kwargs["scheduled_at"] is None or kwargs["scheduled_at"] > datetime.now(timezone.utc)
            assert kwargs["requested_by_user_id"] == user_id
            return task

    class FakePlatformAccountService:
        def __init__(self, _db):
            pass

        async def get_account(self, requested_account_id):
            assert requested_account_id == account_id
            return account

    async def fake_get_request_user(_db, _request):
        return SimpleNamespace(id=user_id, is_active=True, is_admin=False, workspace_id=workspace_id)

    class FakeDB:
        async def commit(self):
            return None

        async def refresh(self, _obj):
            return None

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(executor_api.router, prefix="/api/v1")
    app.dependency_overrides[executor_api.get_db] = lambda: FakeDB()
    monkeypatch.setattr(executor_api, "PublishingService", FakePublishingService)
    monkeypatch.setattr(executor_api, "PlatformAccountService", FakePlatformAccountService)
    monkeypatch.setattr(executor_api, "get_request_user", fake_get_request_user)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/publishing-executors/jobs",
            json={
                "publishing_job_id": str(job_id),
                "platform_account_id": str(account_id),
                "mode": "direct",
            },
        )

    assert response.status_code == 201
    body = response.json()
    assert body["task_run_id"] == str(task_id)
    assert body["task_status"] == "pending"
    assert "params" not in body
    assert "external_execution" not in body
    assert body["platform"] == "xiaohongshu"
    assert body["mode"] == "direct"

    future = datetime.now(timezone.utc) + timedelta(minutes=30)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        scheduled_response = await client.post(
            "/api/v1/publishing-executors/jobs",
            json={
                "publishing_job_id": str(job_id),
                "platform_account_id": str(account_id),
                "mode": "direct",
                "scheduled_at": future.isoformat(),
            },
        )
        past_response = await client.post(
            "/api/v1/publishing-executors/jobs",
            json={
                "publishing_job_id": str(job_id),
                "platform_account_id": str(account_id),
                "mode": "direct",
                "scheduled_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
            },
        )

    assert scheduled_response.status_code == 201
    assert past_response.status_code == 422


def test_phase_f_openapi_contains_executor_and_platform_account_contracts():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert "/api/v1/platform-accounts" in schema["paths"]
    assert "/api/v1/publishing-executors/jobs" in schema["paths"]
    assert "/api/v1/publishing-executors/jobs/{task_run_id}/sync-metrics" in schema["paths"]
    assert "PublishExecutionTaskParams" not in schema["components"]["schemas"]
    assert "ExternalExecutionRef" not in schema["components"]["schemas"]
    assert "PublishLastError" not in schema["components"]["schemas"]
    assert "ContentPerformanceMetrics" in schema["components"]["schemas"]
    assert "/api/v1/content/platform-accounts" not in schema["paths"]
    put_operation = schema["paths"]["/api/v1/publish/jobs/{job_id}/metrics"]["put"]
    assert "410" in put_operation["responses"]
    assert "200" not in put_operation["responses"]
def test_publish_job_public_ledger_redacts_remote_ids_and_artifact_refs():
    from app.api.publish import _public_remote_refs

    public = _public_remote_refs(
        {
            "external_execution": {
                "platform": "wechat_official_account",
                "mode": "draft",
                "remote_id": "appmsg-secret-42",
                "remote_url": "https://mp.weixin.qq.com/cgi-bin/appmsg?token=secret",
                "task_run_id": str(uuid4()),
                "status": "draft_saved",
                "status_summary": "平台已确认草稿",
                "confirmation_scope": "platform",
                "availability": "available",
                "availability_reason": None,
                "availability_observed_at": "2026-07-15T12:02:00+00:00",
                "public_observation_status": "running",
                "evidence_refs": ["artifact://publishing-executors/secret/manifest.json"],
                "platform_timestamp": "2026-07-15T12:00:00+00:00",
                "window_started_at": "2026-07-15T11:59:00+00:00",
                "window_ended_at": "2026-07-15T12:01:00+00:00",
            },
            "actual_metrics": {"content_performance": {"views": 12}},
        }
    )

    external = public["external_execution"]
    assert external["evidence_available"] is True
    assert external["platform_timestamp"] == "2026-07-15T12:00:00+00:00"
    assert external["confirmation_scope"] == "platform"
    assert external["availability"] == "available"
    assert external["public_observation_status"] == "running"
    assert "remote_id" not in external
    assert "remote_url" not in external
    assert "evidence_refs" not in external
    assert public["actual_metrics"]["content_performance"]["views"] == 12
