import json
import importlib
import os
import sys
from pathlib import Path
from types import ModuleType
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import yaml
from fastapi import HTTPException

from app.application.platform_account_service import PlatformAccountService
from app.application.publishing_executor_service import (
    CommandResult,
    ExecutorResult,
    PublishingExecutorService,
    RealPublishingExecutorRunner,
)
from app.application.publishing_service import PublishingService
from app.exceptions import AppError, ConflictError
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun
from app.api import publishing_executors as publishing_executors_api
from app.schemas.publishing_executor import (
    ExternalExecutionRef,
    PublishExecutionAssetRef,
    PublishExecutionCreationSnapshot,
    PublishExecutionPayloadSummary,
    PublishExecutionTaskParams,
    PublishExternalPollTaskParams,
    PublishingExecutorJobResponse,
    PublicContentCandidate,
)


@pytest.mark.asyncio
async def test_capabilities_route_returns_the_disabled_automation_contract(monkeypatch):
    monkeypatch.setattr(
        publishing_executors_api,
        "get_request_user",
        AsyncMock(return_value=SimpleNamespace(id=uuid4())),
    )
    monkeypatch.setattr(
        publishing_executors_api,
        "read_worker_runtime_readiness",
        lambda: {},
    )

    response = await publishing_executors_api.get_publishing_executor_capabilities(
        SimpleNamespace(),
        SimpleNamespace(),
    )

    assert response.draft_polling_enabled is False
    assert response.metrics_pull_enabled is False
    assert response.draft_only_product is True


def test_api_and_worker_share_the_existing_artifact_volume_for_read_only_reconciliation():
    """The ROOT compose file is the one that runs; assert on it, not the legacy.

    This used to read ``docker/content/docker-compose.yml`` and split on
    ``"\\n  content-worker:"``. Two things were wrong with that: the legacy
    stack is not what gets deployed any more, and the root stack had actually
    DROPPED the API-side mount while keeping the worker's — so the assertion
    was green about a file nothing runs and silent about the real gap. The
    manifest reader (``publishing_service.py``) runs in content-api and the
    writer (``publishing_executor_service.py``) in content-worker, so both
    need the volume.
    """
    explicit_root = os.environ.get("CONTENT_REPO_ROOT")
    candidate_roots = (
        [Path(explicit_root)]
        if explicit_root
        else list(Path(__file__).resolve().parents)
    )
    compose_path = next(
        (
            root / "docker-compose.yml"
            for root in candidate_roots
            if (root / "docker-compose.yml").is_file()
        ),
        None,
    )
    assert compose_path is not None, (
        "docker-compose.yml not found; mount the repository root and set "
        "CONTENT_REPO_ROOT when running the API-only test image"
    )
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = compose["services"]

    def artifact_mounts(service: str) -> list[str]:
        return [
            mount
            for mount in services[service].get("volumes", [])
            if "executor-artifacts" in str(mount)
        ]

    api_mounts = artifact_mounts("content-api")
    worker_mounts = artifact_mounts("content-worker")

    # The API reads the manifest: it needs the volume, and read-only is enough.
    assert any(str(m).endswith(":ro") for m in api_mounts), (
        f"content-api must mount the executor artifacts volume read-only, got {api_mounts}"
    )
    assert "content-worker-artifacts:/app/executor-artifacts:ro" in [str(m) for m in api_mounts]
    # The worker writes it: read-write, no ':ro'.
    assert any(not str(m).endswith(":ro") for m in worker_mounts), (
        f"content-worker must mount the executor artifacts volume read-write, got {worker_mounts}"
    )


def _xhs_execution_params(*, job_id=None, account_id=None) -> PublishExecutionTaskParams:
    creation_id = uuid4()
    return PublishExecutionTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=job_id or uuid4(),
        creation_id=creation_id,
        platform_account_id=account_id or uuid4(),
        platform="xiaohongshu",
        mode="draft",
        executor_key="opencli.xiaohongshu.publish",
        creation_snapshot=PublishExecutionCreationSnapshot(
            id=creation_id,
            title="唯一增量草稿",
            content="body",
            content_type="image_post",
        ),
        platform_payload=PublishExecutionPayloadSummary(
            platform="xiaohongshu",
            renderer="xiaohongshu.image_post",
            title="唯一增量草稿",
            description="body",
            images=[PublishExecutionAssetRef(local_path="C:/tmp/cover.png")],
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("prior_status", ["submitted", "failed", "manual_required", "local_draft_saved"])
async def test_one_write_guard_rejects_every_prior_outcome_before_enqueue(monkeypatch, prior_status):
    params = _xhs_execution_params()
    job = SimpleNamespace(
        id=params.publishing_job_id,
        workspace_id=params.workspace_id,
        creation_id=params.creation_id,
        approval_status="confirmed",
        remote_refs={
            "external_execution": {
                "platform": "xiaohongshu",
                "mode": "draft",
                "status": prior_status,
                "task_run_id": str(uuid4()),
            }
        },
        last_error=None,
    )
    account = SimpleNamespace(
        id=params.platform_account_id,
        workspace_id=params.workspace_id,
        platform="xiaohongshu",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
        permissions_json={"allowed_modes": ["draft"]},
    )
    enqueue = AsyncMock()
    task_service = ModuleType("app.application.task_service")
    task_service.enqueue_task = enqueue
    monkeypatch.setitem(sys.modules, "app.application.task_service", task_service)

    with pytest.raises(ConflictError, match="一次草稿写入"):
        await PublishingService(SimpleNamespace()).submit_external_execution_task(
            job=job,
            platform_account=account,
            mode="draft",
            requested_by_user_id=uuid4(),
        )

    enqueue.assert_not_awaited()


@pytest.mark.asyncio
async def test_unique_local_delta_needs_no_saved_time_or_screenshot():
    runner = RealPublishingExecutorRunner()
    runner._run_json_command = AsyncMock(
        return_value=CommandResult(
            args=["opencli", "xiaohongshu", "drafts"],
            returncode=0,
            stdout=json.dumps(
                {
                    "items": [
                        {
                            "id": "s:server-only-local-key",
                            "title": "唯一增量草稿",
                            "image_count": 1,
                        }
                    ]
                }
            ),
            stderr="",
        )
    )
    started_at = datetime.now(timezone.utc) - timedelta(seconds=1)

    result, evidence = await runner._poll_new_xiaohongshu_local_draft(
        drafts_command=["opencli", "xiaohongshu", "drafts"],
        before_ids=set(),
        expected_title="唯一增量草稿",
        expected_image_count=1,
        create_raw=CommandResult(args=["opencli", "publish", "--draft"], returncode=0, stdout="{}", stderr=""),
        created_after=started_at,
        max_attempts=1,
    )

    assert result.status == "local_draft_saved"
    assert result.confirmation_scope == "same_profile_local"
    assert result.platform_timestamp is None
    assert result.remote_id is None
    assert result.confirmed_at >= started_at
    assert "saved_at" not in evidence
    assert "screenshot" not in evidence


@pytest.mark.asyncio
async def test_capacity_100_stops_before_xhs_write_command():
    runner = RealPublishingExecutorRunner()
    baseline = {"items": [{"id": f"s:{index}", "title": f"draft {index}"} for index in range(100)]}
    runner._run_json_command = AsyncMock(
        return_value=CommandResult(
            args=["opencli", "xiaohongshu", "drafts"],
            returncode=0,
            stdout=json.dumps(baseline),
            stderr="",
        )
    )

    result, evidence = await runner._execute_xiaohongshu(
        _xhs_execution_params(),
        SimpleNamespace(id=uuid4()),
    )

    assert result.status == "failed"
    assert result.error_code == "OPENCLI_XIAOHONGSHU_DRAFT_CAPACITY_FULL"
    assert evidence["baseline_count"] == 100
    runner._run_json_command.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_timeout_and_error_preserve_local_draft_fact(monkeypatch):
    job_id = uuid4()
    account_id = uuid4()
    local_key = "s:immutable-local-key"
    job = SimpleNamespace(
        id=job_id,
        remote_refs={
            "external_execution": ExternalExecutionRef(
                platform="xiaohongshu",
                platform_account_id=account_id,
                mode="draft",
                status="local_draft_saved",
                confirmation_scope="same_profile_local",
                local_draft_id=local_key,
                availability="available",
            ).model_dump(mode="json")
        },
        last_error=None,
    )
    account = SimpleNamespace(id=account_id, is_active=True)

    class FakeSession:
        async def get(self, model, entity_id):
            if model is PlatformAccount and entity_id == account_id:
                return account
            return None

        async def flush(self):
            return None

    publishing = PublishingService(FakeSession())
    publishing.get_job = AsyncMock(return_value=job)
    monkeypatch.setattr(
        "app.application.publishing_service.PublishingService",
        lambda _session: publishing,
    )
    params = PublishExternalPollTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=job_id,
        platform_account_id=account_id,
        platform="xiaohongshu",
        mode="draft",
        local_draft_id=local_key,
        expected_title="唯一增量草稿",
        deadline_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )

    with pytest.raises(AppError) as disabled:
        await PublishingExecutorService(FakeSession()).poll_publish_task(
            SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
        )
    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert job.remote_refs["external_execution"]["status"] == "local_draft_saved"
    assert job.remote_refs["external_execution"]["public_observation_status"] == "not_started"


@pytest.mark.asyncio
async def test_poll_restart_is_a_fresh_read_only_window_without_remote_id(monkeypatch):
    params = _xhs_execution_params()
    source_task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
    job = SimpleNamespace(
        id=params.publishing_job_id,
        remote_refs={
            "external_execution": {
                "platform": "xiaohongshu",
                "platform_account_id": str(params.platform_account_id),
                "mode": "draft",
                "status": "local_draft_saved",
                "confirmation_scope": "same_profile_local",
                "local_draft_id": "s:server-only-restart-key",
                "public_observation_status": "manual_required",
            }
        },
    )
    captured = {}

    async def enqueue(_session, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(id=uuid4(), status="pending", params=kwargs["params"])

    task_service = ModuleType("app.application.task_service")
    task_service.enqueue_task = enqueue
    monkeypatch.setitem(sys.modules, "app.application.task_service", task_service)
    class FakeSession:
        async def flush(self):
            return None

    service = PublishingService(FakeSession())
    service.get_job = AsyncMock(return_value=job)

    with pytest.raises(AppError) as disabled:
        await service.restart_external_publish_poll_task(source_task)

    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert captured == {}
    assert job.remote_refs["external_execution"]["status"] == "local_draft_saved"
    assert job.remote_refs["external_execution"]["public_observation_status"] == "manual_required"


@pytest.mark.asyncio
async def test_account_deletion_marks_availability_without_rewriting_history():
    account_id = uuid4()
    workspace_id = uuid4()
    account = SimpleNamespace(id=account_id, workspace_id=workspace_id)
    job = SimpleNamespace(
        remote_refs={
            "external_execution": {
                "platform": "xiaohongshu",
                "platform_account_id": str(account_id),
                "mode": "draft",
                "status": "local_draft_saved",
                "confirmation_scope": "same_profile_local",
                "local_draft_id": "s:history",
                "availability": "available",
                "evidence_refs": ["artifact://immutable"],
            }
        }
    )

    class Scalars:
        def all(self):
            return [job]

    class Result:
        def scalars(self):
            return Scalars()

    class FakeSession:
        async def execute(self, _query):
            return Result()

    service = PlatformAccountService(FakeSession())
    service.get_account = AsyncMock(return_value=account)
    service.repo.delete = AsyncMock()

    await service.delete_account(account_id)

    external = job.remote_refs["external_execution"]
    assert external["status"] == "local_draft_saved"
    assert external["availability"] == "unavailable"
    assert external["availability_reason"] == "platform_account_deleted"
    assert external["evidence_refs"] == ["artifact://immutable"]
    service.repo.delete.assert_awaited_once_with(account)


@pytest.mark.asyncio
async def test_historical_reconciliation_enqueues_only_read_only_confirmation(monkeypatch, tmp_path):
    params = _xhs_execution_params()
    source_id = uuid4()
    created_at = datetime.now(timezone.utc) - timedelta(minutes=2)
    source_task = SimpleNamespace(
        id=source_id,
        created_at=created_at,
        params=params.model_dump(mode="json"),
    )
    manifest_dir = tmp_path / str(source_id)
    manifest_dir.mkdir()
    (manifest_dir / "manifest.json").write_text(
        json.dumps(
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "raw": {"baseline_ids": ["s:older-draft"]},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "app.application.publishing_service.settings.CONTENT_EXECUTOR_ARTIFACT_DIR",
        str(tmp_path),
    )
    captured = {}

    async def enqueue(_session, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(id=uuid4(), params=kwargs["params"], status="pending")

    task_service = ModuleType("app.application.task_service")
    task_service.enqueue_task = enqueue
    monkeypatch.setitem(sys.modules, "app.application.task_service", task_service)
    service = PublishingService(SimpleNamespace())
    service.get_job = AsyncMock(
        return_value=SimpleNamespace(
            id=params.publishing_job_id,
            remote_refs={
                "external_execution": {
                    "platform": "xiaohongshu",
                    "mode": "draft",
                    "status": "failed",
                    "task_run_id": str(source_id),
                }
            },
        )
    )

    await service.submit_external_draft_confirmation_task(source_task)

    assert captured["task_type"] == "publish.external.draft.confirm"
    assert captured["params"]["source_task_run_id"] == str(source_id)
    assert captured["params"]["baseline_ids"] == ["s:older-draft"]
    assert "execute" not in captured["task_type"]


@pytest.mark.asyncio
async def test_metrics_24h_and_manual_overlap_reuse_same_unique_key(monkeypatch):
    params = _xhs_execution_params()
    source_task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
    job = SimpleNamespace(
        id=params.publishing_job_id,
        remote_refs={
            "external_execution": {
                "platform": "xiaohongshu",
                "platform_account_id": str(params.platform_account_id),
                "mode": "draft",
                "status": "completed",
                "remote_id": "real-public-note-id",
            }
        },
    )
    calls = []
    canonical = SimpleNamespace(id=uuid4(), status="pending")

    async def enqueue(_session, **kwargs):
        calls.append(kwargs)
        return canonical

    task_service = ModuleType("app.application.task_service")
    task_service.enqueue_task = enqueue
    monkeypatch.setitem(sys.modules, "app.application.task_service", task_service)
    service = PublishingService(SimpleNamespace())
    service.get_job = AsyncMock(return_value=job)
    scheduled_at = datetime.now(timezone.utc) + timedelta(hours=24)

    with pytest.raises(AppError) as disabled:
        await service.submit_external_metrics_pull_task(source_task, scheduled_at=scheduled_at)

    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert calls == []


def test_public_executor_dto_redacts_local_remote_and_safe_error_details():
    now = datetime.now(timezone.utc)
    public = PublishingExecutorJobResponse(
        task_run_id=uuid4(),
        publishing_job_id=uuid4(),
        platform_account_id=uuid4(),
        task_status="failed",
        platform="xiaohongshu",
        mode="draft",
        platform_status="local_draft_saved",
        confirmation_scope="same_profile_local",
        availability="available",
        public_observation_status="failed",
        status_message="同一 Profile 本地草稿已确认",
        failure_message="公开内容核验暂未完成，请重试。",
        evidence_available=True,
        public_candidates=[
            PublicContentCandidate(
                public_url="https://www.xiaohongshu.com/explore/public",
                title="人工改过的标题",
                remote_id="must-be-ignored",
                evidence_ref="artifact://must-be-ignored",
            )
        ],
        created_at=now,
        updated_at=now,
        remote_id="must-be-ignored",
        local_draft_id="s:must-be-ignored",
        evidence_refs=["artifact://must-be-ignored"],
        last_error={"debug_refs": ["cookie=must-be-ignored"]},
    ).model_dump(mode="json")
    serialized = json.dumps(public)

    assert "public_url" in serialized
    assert "must-be-ignored" not in serialized
    assert "remote_id" not in public
    assert "local_draft_id" not in public
    assert "evidence_refs" not in public
    assert "debug_refs" not in public


@pytest.mark.asyncio
async def test_candidate_confirmation_requires_submitter_or_admin_takeover(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql+asyncpg://ship:ship@127.0.0.1:5432/ship",
    )
    executor_api = importlib.import_module("app.api.publishing_executors")
    submitter_id = uuid4()
    workspace_id = uuid4()
    source_task = SimpleNamespace(id=uuid4())
    job = SimpleNamespace(id=uuid4(), workspace_id=workspace_id)
    monkeypatch.setattr(
        executor_api,
        "_original_submission_user_id",
        AsyncMock(return_value=submitter_id),
    )

    original = SimpleNamespace(
        id=submitter_id,
        is_active=True,
        is_admin=False,
        workspace_id=workspace_id,
        email="submitter@example.test",
    )
    active_submitter = SimpleNamespace(**original.__dict__)

    class FakeDb:
        def __init__(self, submitter):
            self.submitter = submitter

        async def get(self, _model, _entity_id):
            return self.submitter

    assert await executor_api._candidate_confirmation_authority(
        FakeDb(active_submitter), actor=original, job=job, source_task=source_task
    ) == "original_submitter"

    unrelated = SimpleNamespace(
        id=uuid4(),
        is_active=True,
        is_admin=False,
        workspace_id=workspace_id,
        email="other@example.test",
    )
    with pytest.raises(HTTPException) as denied:
        await executor_api._candidate_confirmation_authority(
            FakeDb(active_submitter), actor=unrelated, job=job, source_task=source_task
        )
    assert denied.value.status_code == 403

    inactive_submitter = SimpleNamespace(**{**original.__dict__, "is_active": False})
    workspace_admin = SimpleNamespace(
        id=uuid4(),
        is_active=True,
        is_admin=True,
        content_role="workspace_admin",
        workspace_id=workspace_id,
        email="workspace-admin@example.test",
    )
    assert await executor_api._candidate_confirmation_authority(
        FakeDb(inactive_submitter), actor=workspace_admin, job=job, source_task=source_task
    ) == "workspace_admin_takeover"
