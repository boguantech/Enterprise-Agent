from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://content:content@127.0.0.1:55443/content")

from app.api.publishing_executors import _candidate_confirmation_authority, _executor_job_response
from app.application.publishing_executor_service import (
    ExecutorResult,
    PublishingExecutorRunner,
    PublishingExecutorService,
    _wechat_api_create_draft,
    _wechat_api_get_draft,
    _wechat_api_direct_publish,
    map_opencli_weixin_draft_result,
    map_opencli_xiaohongshu_public_note_result,
    map_wechatsync_weixin_draft_result,
)
from app.application.publishing_service import PublishingService
from app.config import settings
from app.exceptions import AppError, ConflictError
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun
from app.models.user import User
from app.schemas.publishing_executor import (
    ContentPerformanceMetrics,
    ExternalExecutionRef,
    PublishDraftConfirmationTaskParams,
    PublishExecutionAssetRef,
    PublishExecutionPayloadSummary,
    PublishExecutionTaskParams,
    PublishExternalPollTaskParams,
    PublicContentCandidate,
    PublicContentCandidateEvidence,
)


def test_xiaohongshu_local_draft_ref_never_accepts_remote_id():
    ref = ExternalExecutionRef(
        platform="xiaohongshu",
        mode="draft",
        status="local_draft_saved",
        confirmation_scope="same_profile_local",
        local_draft_id="s:abc",
        evidence_refs=["opencli://xiaohongshu/drafts/local"],
    )
    assert ref.remote_id is None
    with pytest.raises(ValueError):
        ExternalExecutionRef(
            platform="xiaohongshu", mode="draft", status="local_draft_saved",
            confirmation_scope="same_profile_local", local_draft_id="s:abc", remote_id="note-1",
        )


def test_local_poll_params_require_local_or_platform_identity():
    base = dict(
        workspace_id=uuid4(), publishing_job_id=uuid4(), platform_account_id=uuid4(),
        platform="xiaohongshu", mode="draft", deadline_at=datetime.now(timezone.utc),
    )
    assert PublishExternalPollTaskParams(**base, local_draft_id="s:abc").local_draft_id == "s:abc"
    with pytest.raises(ValueError):
        PublishExternalPollTaskParams(**base)


def test_creator_notes_edited_title_returns_safe_public_candidates():
    now = datetime.now(timezone.utc)
    result = map_opencli_xiaohongshu_public_note_result(
        {
            "notes": [
                {
                    "id": "note-raw-123",
                    "title": "人类发布时修改后的标题",
                    "published_at": now.isoformat(),
                    "views": "12",
                    "likes": 3,
                }
            ]
        },
        expected_title="草稿原标题",
        observation_started_at=now - timedelta(minutes=5),
        observation_ended_at=now + timedelta(minutes=5),
    )

    assert result.ok is True
    assert result.status == "manual_required"
    assert result.public_candidates[0].remote_id == "note-raw-123"
    public = PublicContentCandidate(
        public_url=result.public_candidates[0].public_url,
        title=result.public_candidates[0].title,
        published_at=result.public_candidates[0].published_at,
        counters=result.public_candidates[0].counters,
    ).model_dump(mode="json")
    assert "remote_id" not in public
    assert public["counters"] == {"views": 12, "likes": 3}


def test_creator_notes_automatic_binding_requires_unique_exact_in_window_candidate():
    now = datetime.now(timezone.utc)
    result = map_opencli_xiaohongshu_public_note_result(
        {
            "notes": [
                {"id": "old-note", "title": "草稿标题", "published_at": (now - timedelta(days=2)).isoformat()},
                {"id": "new-note", "title": "  草稿标题 ", "published_at": now.isoformat()},
            ]
        },
        expected_title="草稿标题",
        observation_started_at=now - timedelta(hours=1),
        observation_ended_at=now + timedelta(hours=1),
    )

    assert result.status == "completed"
    assert result.remote_id == "new-note"
    assert result.remote_url.endswith("/new-note")

class StubPublishingExecutorRunner(PublishingExecutorRunner):
    async def execute(self, params, account, task):
        short = str(params.publishing_job_id).split("-", 1)[0]
        return ExecutorResult(
            ok=True,
            status="draft_saved",
            remote_id=f"draft-{short}",
            task_id=f"stub-draft-{short}",
            status_summary="测试草稿已确认",
            evidence_refs=[f"test://publishing-executors/{task.id}/execute"],
            platform_confirmed=True,
        )

    async def poll_publish(self, params, account, task):
        short = str(params.publishing_job_id).split("-", 1)[0]
        return ExecutorResult(
            ok=True,
            status="completed",
            remote_id=f"published-{short}",
            task_id=f"stub-poll-{short}",
            status_summary="测试轮询已确认",
            evidence_refs=[f"test://publishing-executors/{task.id}/poll"],
            platform_confirmed=True,
        )

    async def pull_metrics(self, params, account, task):
        now = datetime.now(timezone.utc)
        return ExecutorResult(
            ok=True,
            status="completed",
            metrics=ContentPerformanceMetrics(
                views=1000,
                likes=88,
                comments=12,
                shares=6,
                saves=24,
                snapshot_at=now,
                source=params.source,
                recorded_at=now,
            ),
            status_summary="测试指标已读取",
            evidence_refs=[f"test://publishing-executors/{task.id}/metrics"],
            platform_confirmed=True,
        )


class PendingStubPublishingExecutorRunner(StubPublishingExecutorRunner):
    async def poll_publish(self, params, account, task):
        return ExecutorResult(ok=True, status="running", status_summary="草稿仍未公开")


@pytest.mark.asyncio
async def test_recovered_draft_confirmation_stops_without_public_poll(monkeypatch):
    workspace_id = uuid4()
    job_id = uuid4()
    account_id = uuid4()
    confirmation_task_id = uuid4()
    now = datetime.now(timezone.utc)
    params = PublishDraftConfirmationTaskParams(
        workspace_id=workspace_id,
        publishing_job_id=job_id,
        platform_account_id=account_id,
        platform="wechat_official_account",
        source_task_run_id=uuid4(),
        expected_title="已有公众号草稿",
        baseline_ids=[],
        window_started_at=now - timedelta(minutes=2),
        window_ended_at=now,
    )
    account = SimpleNamespace(id=account_id, workspace_id=workspace_id, platform=params.platform, is_active=True)
    enqueued: dict[str, object] = {}

    class FakeSession:
        async def get(self, model, entity_id):
            if model is PlatformAccount and entity_id == account_id:
                return account
            return None

    class ConfirmationRunner(StubPublishingExecutorRunner):
        async def confirm_draft(self, _params, _account, task):
            return ExecutorResult(
                ok=True,
                status="draft_saved",
                remote_id="100000001",
                task_id="opencli-draft-100000001",
                status_summary="平台已确认草稿创建成功",
                evidence_refs=[f"artifact://publishing-executors/{task.id}/manifest.json"],
                platform_confirmed=True,
                platform_timestamp=now,
                window_started_at=params.window_started_at,
                window_ended_at=params.window_ended_at,
                confirmed_at=now,
            )

    class FakePublishingService:
        def __init__(self, _session):
            pass

        async def record_external_execution_success(self, _job_id, data):
            enqueued["recorded"] = data

        async def submit_external_publish_poll_task(self, task_run, *, scheduled_at=None, poll_attempt=0, deadline_at=None):
            enqueued["task_run_id"] = task_run.id
            enqueued["scheduled_at"] = scheduled_at
            return SimpleNamespace(id=uuid4(), status="pending")

    monkeypatch.setattr("app.application.publishing_service.PublishingService", FakePublishingService)
    monkeypatch.setattr("app.application.publishing_executor_service.acquire_account_task_lock", AsyncMock())
    task = SimpleNamespace(id=confirmation_task_id, params=params.model_dump(mode="json"))

    await PublishingExecutorService(FakeSession(), runner=ConfirmationRunner()).confirm_draft_task(task)

    assert "recorded" in enqueued
    assert "task_run_id" not in enqueued
    assert "scheduled_at" not in enqueued


def _execution_params(
    *,
    workspace_id=None,
    job_id=None,
    creation_id=None,
    account_id=None,
    platform="xiaohongshu",
    mode="draft",
) -> PublishExecutionTaskParams:
    workspace_id = workspace_id or uuid4()
    job_id = job_id or uuid4()
    creation_id = creation_id or uuid4()
    account_id = account_id or uuid4()
    return PublishExecutionTaskParams(
        workspace_id=workspace_id,
        publishing_job_id=job_id,
        creation_id=creation_id,
        platform_account_id=account_id,
        platform=platform,
        mode=mode,
        executor_key=f"fake.{platform}",
        creation_snapshot={"id": creation_id, "title": "Draft title", "content": "body"},
        assets=[],
    )


def test_wechatsync_mapping_without_platform_evidence_is_not_success():
    result = map_wechatsync_weixin_draft_result(
        {
            "appMsgId": "10000042",
            "draftUrl": "https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit&appmsgid=10000042",
            "draftOnly": True,
        }
    )

    assert result.ok is False
    assert result.error_code == "DRAFT_RESULT_UNCONFIRMED"


def test_opencli_weixin_fallback_without_stable_id_is_not_success():
    result = map_opencli_weixin_draft_result({"status": "ok", "detail": "draft created"})

    assert result.ok is False
    assert result.error_code == "REMOTE_ID_NOT_FOUND"
    assert result.status == "failed"


def test_opencli_weixin_mapping_requires_platform_confirmation_and_uses_returned_evidence():
    result = map_opencli_weixin_draft_result(
        {
            "appMsgId": "10000042",
            "platform_confirmed": True,
            "platform_evidence_refs": ["platform://weixin/drafts/10000042"],
        }
    )

    assert result.ok is True
    assert result.platform_confirmed is True
    assert result.evidence_refs == ["platform://weixin/drafts/10000042"]


def test_wechat_api_create_draft_uploads_thumb_and_returns_media_id(monkeypatch, tmp_path):
    cover = tmp_path / "cover.jpg"
    cover.write_bytes(b"fake-image")
    params = _execution_params(platform="wechat_official_account", mode="draft").model_copy(
        update={
            "platform_payload": PublishExecutionPayloadSummary(
                platform="wechat_official_account",
                renderer="wechat.article.v1",
                title="Draft title",
                body_html="<section>Hello</section>",
                digest="Summary",
                author="Author",
                cover=PublishExecutionAssetRef(local_path=str(cover), kind="image", role="cover"),
            )
        }
    )
    account = SimpleNamespace(credentials={"appid": "wx-app", "appsecret": "wx-secret"}, credential_meta={})
    uploads: list[tuple[str, str]] = []

    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_get",
        lambda path, query: {"access_token": "token", "expires_in": 7200},
    )
    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_upload_file",
        lambda path, query, file_path, field_name: uploads.append((path, file_path.name)) or {"media_id": "thumb-1"},
    )
    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_post",
        lambda path, query, payload: {"media_id": "draft-media-1"},
    )

    result = _wechat_api_create_draft(params, account)

    assert result["media_id"] == "draft-media-1"
    assert result["thumb_media_id"] == "thumb-1"
    assert uploads == [("/material/add_material", "cover.jpg")]


def test_wechat_api_get_draft_confirms_media_id_through_official_detail(monkeypatch):
    account = SimpleNamespace(credentials={"appid": "wx-app", "appsecret": "wx-secret"}, credential_meta={})
    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_access_token",
        lambda account_arg: ("token", {"expires_in": 7200}),
    )
    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_post",
        lambda path, query, payload: {"media_id": payload["media_id"], "news_item": [{"title": "Draft title"}]},
    )

    result = _wechat_api_get_draft("draft-media-1", account)

    assert result["media_id"] == "draft-media-1"
    assert result["status"] == "draft"
    assert result["platform_confirmed"] is True


def test_wechat_api_direct_reuses_draft_and_submits_freepublish(monkeypatch):
    params = _execution_params(platform="wechat_official_account", mode="direct")
    account = SimpleNamespace(credentials={"appid": "wx-app", "appsecret": "wx-secret"}, credential_meta={})
    calls: list[str] = []

    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_create_draft",
        lambda params_arg, account_arg: {"media_id": "draft-media-1", "draft": {"media_id": "draft-media-1"}},
    )
    monkeypatch.setattr(
        "app.application.publishing_executor_service._wechat_api_access_token",
        lambda account_arg: ("token", {"expires_in": 7200}),
    )

    def fake_post(path, query, payload):
        calls.append(path)
        if path == "/freepublish/submit":
            return {"publish_id": "publish-1"}
        return {"article_url": "https://mp.weixin.qq.com/s/demo"}

    monkeypatch.setattr("app.application.publishing_executor_service._wechat_api_post", fake_post)

    result = _wechat_api_direct_publish(params, account)

    assert result["media_id"] == "draft-media-1"
    assert result["publish_id"] == "publish-1"
    assert result["article_url"] == "https://mp.weixin.qq.com/s/demo"
    assert calls == ["/freepublish/submit", "/freepublish/get"]


async def test_direct_mode_requires_explicit_allowed_mode_even_when_permissions_empty(monkeypatch):
    workspace_id = uuid4()
    job_id = uuid4()
    creation_id = uuid4()
    account_id = uuid4()
    creation = SimpleNamespace(
        id=creation_id,
        workspace_id=workspace_id,
        title="Draft title",
        content="body",
        content_type="article",
        tags=[],
        cover_image_url=None,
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
            "title": "Draft title",
            "content": "body",
            "content_type": "article",
            "tags": [],
            "cover_image_url": None,
            "structured_content": {},
            "source_app": "article",
            "source_note": None,
        },
    )
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
        permissions_json={},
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

    with pytest.raises(ConflictError):
        await svc.submit_external_execution_task(job=job, platform_account=account, mode="direct")

    task = await svc.submit_external_execution_task(job=job, platform_account=account, mode="draft")
    params = PublishExecutionTaskParams.model_validate(task.params)

    assert captured["task_type"] == "publish.external.execute"
    assert params.mode == "draft"


async def test_metrics_sync_rejects_draft_saved_and_accepts_completed(monkeypatch):
    params = _execution_params()
    task_run = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
    job = SimpleNamespace(
        id=params.publishing_job_id,
        remote_refs={
            "external_execution": {
                "platform": params.platform,
                "mode": params.mode,
                "remote_id": "xhs-draft-1",
                "remote_url": "https://creator.xiaohongshu.com/drafts/xhs-draft-1",
                "status": "draft_saved",
                "evidence_refs": [],
            }
        },
    )

    class FakeSession:
        pass

    svc = PublishingService(FakeSession())
    svc.get_job = AsyncMock(return_value=job)

    with pytest.raises(AppError) as disabled:
        await svc.submit_external_metrics_pull_task(task_run)
    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert disabled.value.status_code == 410


@pytest.mark.asyncio
async def test_public_poll_accepts_recovered_confirmation_task_params(monkeypatch):
    now = datetime.now(timezone.utc)
    params = PublishDraftConfirmationTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=uuid4(),
        platform_account_id=uuid4(),
        platform="wechat_official_account",
        source_task_run_id=uuid4(),
        expected_title="已有公众号草稿",
        baseline_ids=[],
        window_started_at=now - timedelta(minutes=2),
        window_ended_at=now,
    )
    task_run = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
    job = SimpleNamespace(
        id=params.publishing_job_id,
        remote_refs={
            "external_execution": {
                "platform": params.platform,
                "mode": "draft",
                "remote_id": "100000001",
                "status": "draft_saved",
                "evidence_refs": ["artifact://confirmation/manifest.json"],
            }
        },
    )
    created: dict[str, object] = {}

    async def fake_enqueue_task(_session, **kwargs):
        created.update(kwargs)
        return SimpleNamespace(id=uuid4(), status="pending", params=kwargs["params"])

    monkeypatch.setattr("app.application.task_service.enqueue_task", fake_enqueue_task)
    class FakeSession:
        async def flush(self):
            return None

    svc = PublishingService(FakeSession())
    svc.get_job = AsyncMock(return_value=job)

    with pytest.raises(AppError) as disabled:
        await svc.submit_external_publish_poll_task(task_run)
    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert disabled.value.status_code == 410
    assert created == {}


async def test_poll_completion_preserves_existing_draft_evidence_refs():
    job = SimpleNamespace(
        id=uuid4(),
        remote_refs={
            "external_execution": {
                "platform": "xiaohongshu",
                "mode": "draft",
                "remote_id": "xhs-draft-1",
                "remote_url": "https://creator.xiaohongshu.com/drafts/xhs-draft-1",
                "status": "draft_saved",
                "evidence_refs": ["fake://draft-evidence"],
            }
        },
        last_error=None,
    )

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
            "mode": "draft",
            "remote_id": "xhs-note-1",
            "remote_url": "https://www.xiaohongshu.com/explore/xhs-note-1",
            "status": "completed",
            "evidence_refs": ["fake://poll-evidence"],
        },
    )

    evidence_refs = job.remote_refs["external_execution"]["evidence_refs"]
    assert evidence_refs == ["fake://draft-evidence", "fake://poll-evidence"]


@pytest.mark.asyncio
async def test_dormant_candidate_confirmation_audits_without_metrics_schedule():
    now = datetime.now(timezone.utc)
    job_id = uuid4()
    actor_id = uuid4()
    params = PublishExternalPollTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=job_id,
        platform_account_id=uuid4(),
        platform="xiaohongshu",
        mode="draft",
        local_draft_id="s:server-only",
        source_task_run_id=uuid4(),
        expected_title="原标题",
        observation_started_at=now - timedelta(hours=1),
        deadline_at=now + timedelta(hours=23),
    )
    source_task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
    candidate = PublicContentCandidateEvidence(
        remote_id="real-note-id",
        public_url="https://www.xiaohongshu.com/explore/real-note-id",
        title="编辑后的标题",
        published_at=now,
        counters={"views": 9},
        evidence_ref="artifact://creator-notes/candidate",
    )
    job = SimpleNamespace(
        id=job_id,
        remote_refs={
            "external_execution": ExternalExecutionRef(
                platform="xiaohongshu",
                mode="draft",
                status="local_draft_saved",
                confirmation_scope="same_profile_local",
                local_draft_id="s:server-only",
                public_observation_status="manual_required",
                public_candidates=[candidate],
            ).model_dump(mode="json")
        },
    )
    svc = PublishingService(SimpleNamespace())
    svc.get_job = AsyncMock(return_value=job)
    recorded: dict[str, object] = {}

    async def record_success(_job_id, ref):
        recorded["ref"] = ref
        return job

    async def schedule_metrics(task, *, scheduled_at=None):
        recorded["source_task"] = task
        recorded["scheduled_at"] = scheduled_at
        return SimpleNamespace(id=uuid4(), status="pending")

    svc.record_external_execution_success = record_success
    svc.submit_external_metrics_pull_task = schedule_metrics

    _, metrics_task = await svc.confirm_public_candidate(
        job_id=job_id,
        source_task=source_task,
        public_url=candidate.public_url,
        actor_user_id=actor_id,
        authority="original_submitter",
    )

    ref = recorded["ref"]
    assert ref.status == "completed"
    assert ref.remote_id == "real-note-id"
    assert ref.public_candidate_confirmation.actor_user_id == actor_id
    assert ref.public_candidate_confirmation.authority == "original_submitter"
    assert "source_task" not in recorded
    assert "scheduled_at" not in recorded
    assert metrics_task is source_task


@pytest.mark.asyncio
async def test_candidate_confirmation_authority_requires_submitter_or_unavailable_admin(monkeypatch):
    submitter_id = uuid4()
    workspace_id = uuid4()
    job_id = uuid4()
    account_id = uuid4()
    execution = SimpleNamespace(
        id=uuid4(),
        params=PublishExecutionTaskParams(
            workspace_id=workspace_id,
            publishing_job_id=job_id,
            creation_id=uuid4(),
            platform_account_id=account_id,
            platform="xiaohongshu",
            mode="draft",
            executor_key="opencli.xiaohongshu.publish",
            creation_snapshot={"id": uuid4(), "title": "草稿"},
            requested_by_user_id=submitter_id,
        ).model_dump(mode="json"),
    )
    poll = SimpleNamespace(
        id=uuid4(),
        params=PublishExternalPollTaskParams(
            workspace_id=workspace_id,
            publishing_job_id=job_id,
            platform_account_id=account_id,
            platform="xiaohongshu",
            mode="draft",
            local_draft_id="s:server-only",
            source_task_run_id=execution.id,
            deadline_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ).model_dump(mode="json"),
    )
    submitter = SimpleNamespace(id=submitter_id, is_active=True, workspace_id=workspace_id)

    class FakeSession:
        async def get(self, model, entity_id):
            if model is TaskRun and entity_id == execution.id:
                return execution
            if model is User and entity_id == submitter_id:
                return submitter
            return None

    db = FakeSession()
    job = SimpleNamespace(workspace_id=workspace_id)
    actor = SimpleNamespace(id=submitter_id, is_active=True, is_admin=False, workspace_id=workspace_id)
    assert await _candidate_confirmation_authority(db, actor=actor, job=job, source_task=poll) == "original_submitter"

    admin = SimpleNamespace(
        id=uuid4(),
        is_active=True,
        is_admin=True,
        content_enabled=True,
        content_role="workspace_admin",
        workspace_id=workspace_id,
        email="admin@example.com",
    )
    with pytest.raises(HTTPException) as exc:
        await _candidate_confirmation_authority(db, actor=admin, job=job, source_task=poll)
    assert exc.value.status_code == 403

    submitter.is_active = False
    assert await _candidate_confirmation_authority(db, actor=admin, job=job, source_task=poll) == "workspace_admin_takeover"

    global_admin = SimpleNamespace(id=uuid4(), is_active=True, is_admin=True, workspace_id=None, email="root@example.com")
    monkeypatch.setattr("app.api.publishing_executors.is_global_admin_account", lambda actor: actor is global_admin)
    assert await _candidate_confirmation_authority(
        db, actor=global_admin, job=job, source_task=poll
    ) == "global_admin_takeover"


@pytest.mark.asyncio
async def test_executor_response_projects_candidates_without_raw_note_id(monkeypatch):
    now = datetime.now(timezone.utc)
    params = PublishExternalPollTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=uuid4(),
        platform_account_id=uuid4(),
        platform="xiaohongshu",
        mode="draft",
        local_draft_id="s:server-only",
        deadline_at=now + timedelta(hours=1),
    )
    task = SimpleNamespace(
        id=uuid4(),
        params=params.model_dump(mode="json"),
        status="completed",
        created_at=now,
        updated_at=now,
    )
    job = SimpleNamespace(
        id=params.publishing_job_id,
        last_error=None,
        remote_refs={
            "external_execution": ExternalExecutionRef(
                platform="xiaohongshu",
                mode="draft",
                status="local_draft_saved",
                confirmation_scope="same_profile_local",
                local_draft_id="s:server-only",
                public_observation_status="manual_required",
                public_candidates=[
                    PublicContentCandidateEvidence(
                        remote_id="raw-note-id",
                        public_url="https://www.xiaohongshu.com/explore/raw-note-id",
                        title="编辑标题",
                        published_at=now,
                        counters={"views": 2},
                    )
                ],
            ).model_dump(mode="json")
        },
    )
    monkeypatch.setattr(PublishingService, "get_job", AsyncMock(return_value=job))

    response = await _executor_job_response(SimpleNamespace(), task)

    public_candidate = response.public_candidates[0].model_dump(mode="json")
    assert "remote_id" not in public_candidate
    assert public_candidate == {
        "public_url": "https://www.xiaohongshu.com/explore/raw-note-id",
        "title": "编辑标题",
        "published_at": now.isoformat().replace("+00:00", "Z"),
        "counters": {"views": 2},
    }


async def test_injected_runner_stops_after_draft_without_automatic_poll_or_metrics(monkeypatch):
    workspace_id = uuid4()
    job_id = uuid4()
    creation_id = uuid4()
    account_id = uuid4()
    params = _execution_params(
        workspace_id=workspace_id,
        job_id=job_id,
        creation_id=creation_id,
        account_id=account_id,
        platform="xiaohongshu",
        mode="draft",
    )
    job = SimpleNamespace(id=job_id, remote_refs={}, last_error=None)
    account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
    )
    enqueued_poll: dict[str, object] = {}

    class FakeSession:
        async def get(self, model, entity_id):
            if model is PlatformAccount and entity_id == account_id:
                return account
            return None

    class FakePublishingService:
        def __init__(self, _session):
            pass

        async def record_external_execution_success(self, _job_id, data):
            ref = data if isinstance(data, ExternalExecutionRef) else ExternalExecutionRef.model_validate(data)
            refs = dict(job.remote_refs or {})
            refs["external_execution"] = ref.model_dump(mode="json")
            job.remote_refs = refs
            job.last_error = None
            return job

        async def record_external_execution_failure(self, _job_id, error):
            job.last_error = error.model_dump(mode="json")
            return job

        async def submit_external_publish_poll_task(self, task_run, *, scheduled_at=None, poll_attempt=0, deadline_at=None):
            external = ExternalExecutionRef.model_validate(job.remote_refs["external_execution"])
            poll_params = PublishExternalPollTaskParams(
                workspace_id=params.workspace_id,
                publishing_job_id=params.publishing_job_id,
                platform_account_id=params.platform_account_id,
                platform=params.platform,
                mode=params.mode,
                draft_remote_id=external.remote_id,
                draft_remote_url=external.remote_url,
                source_task_run_id=task_run.id,
                poll_attempt=poll_attempt,
                deadline_at=deadline_at or (datetime.now(timezone.utc) + timedelta(hours=24)),
            )
            enqueued_poll["scheduled_at"] = scheduled_at
            enqueued_poll["params"] = poll_params.model_dump(mode="json")
            return SimpleNamespace(id=uuid4(), status="pending", params=enqueued_poll["params"])

        async def merge_content_performance_metrics(self, _job_id, metrics):
            refs = dict(job.remote_refs or {})
            actual_metrics = dict(refs.get("actual_metrics") or {})
            actual_metrics["content_performance"] = metrics.model_dump(mode="json")
            refs["actual_metrics"] = actual_metrics
            job.remote_refs = refs
            return job

    monkeypatch.setattr("app.application.publishing_service.PublishingService", FakePublishingService)
    svc = PublishingExecutorService(FakeSession(), runner=StubPublishingExecutorRunner())
    svc._preflight_account = AsyncMock(return_value=None)
    execute_task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))

    await svc.execute_task(execute_task)

    external = job.remote_refs["external_execution"]
    assert external["status"] == "draft_saved"
    assert external["remote_id"].startswith("draft-")
    assert enqueued_poll == {}
    assert "actual_metrics" not in job.remote_refs


async def test_poll_deadline_expires_to_manual_required(monkeypatch):
    params = PublishExternalPollTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=uuid4(),
        platform_account_id=uuid4(),
        platform="wechat_official_account",
        mode="draft",
        draft_remote_id="appmsg-1",
        draft_remote_url="https://mp.weixin.qq.com/cgi-bin/appmsg?appmsgid=appmsg-1",
        poll_attempt=3,
        deadline_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )
    job = SimpleNamespace(id=params.publishing_job_id, remote_refs={}, last_error=None)
    account = SimpleNamespace(id=params.platform_account_id, is_active=True)

    class FakeSession:
        async def get(self, model, entity_id):
            if model is PlatformAccount and entity_id == params.platform_account_id:
                return account
            return None

    class FakePublishingService:
        def __init__(self, _session):
            pass

        async def record_external_execution_success(self, _job_id, data):
            ref = data if isinstance(data, ExternalExecutionRef) else ExternalExecutionRef.model_validate(data)
            job.remote_refs = {"external_execution": ref.model_dump(mode="json")}
            return job

    monkeypatch.setattr("app.application.publishing_service.PublishingService", FakePublishingService)
    svc = PublishingExecutorService(FakeSession(), runner=PendingStubPublishingExecutorRunner())

    with pytest.raises(AppError) as disabled:
        await svc.poll_publish_task(SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json")))
    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert disabled.value.status_code == 410
    assert job.remote_refs == {}


def test_phase_g_openapi_keeps_poll_internally_scoped():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert "PublishExternalPollTaskParams" not in schema["components"]["schemas"]
    assert "PublishLastError" not in schema["components"]["schemas"]
    assert "/api/v1/publishing-executors/jobs/{task_run_id}/sync-metrics" in schema["paths"]
    assert "/api/v1/content/publishing-executors/jobs" not in schema["paths"]
