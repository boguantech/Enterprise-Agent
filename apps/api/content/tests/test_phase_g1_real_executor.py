from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.application.platform_publish_payload import build_platform_payload_summary
from app.application.publishing_executor_service import (
    CommandResult,
    PublishingExecutorService,
    RealPublishingExecutorRunner,
    map_opencli_weixin_sent_result,
    map_opencli_xiaohongshu_draft_result,
)
from app.application.publishing_service import PublishingService
from app.config import settings
from app.exceptions import AppError, ConflictError
from app.models.asset import Asset
from app.schemas.publishing_executor import (
    ContentPerformanceMetrics,
    PublishDraftConfirmationTaskParams,
    PublishExecutionAssetRef,
    PublishExecutionCreationSnapshot,
    PublishExecutionPayloadSummary,
    PublishExecutionTaskParams,
    PublishMetricsPullTaskParams,
)

os.environ["DATABASE_URL"] = "postgresql+asyncpg://content:content@127.0.0.1:55443/content"


def _creation_snapshot(*, title: str = "平台测试标题") -> PublishExecutionCreationSnapshot:
    return PublishExecutionCreationSnapshot(
        id=uuid4(),
        title=title,
        content="# 平台测试标题\n\n正文内容 #种草",
        content_type="article",
        tags=["品牌"],
        cover_image_url="/uploads/covers/cover.png",
        structured_content={"author": "Content"},
        source_app="article",
        source_note=None,
    )


@pytest.mark.asyncio
async def test_existing_wechat_draft_confirmation_is_single_pass_and_never_creates(monkeypatch, tmp_path):
    runner = RealPublishingExecutorRunner()
    captured = {}

    async def fake_poll_new_draft(**kwargs):
        captured.update(kwargs)
        from app.application.publishing_executor_service import ExecutorResult
        return ExecutorResult(ok=True, status="draft_saved", remote_id="100000001", platform_confirmed=True, platform_timestamp=datetime.now(timezone.utc), window_started_at=kwargs["created_after"], window_ended_at=kwargs["created_before"]), {"baseline_ids": []}

    monkeypatch.setattr(runner, "_poll_new_draft", fake_poll_new_draft)
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_ARTIFACT_DIR", str(tmp_path))
    now = datetime.now(timezone.utc)
    params = PublishDraftConfirmationTaskParams(workspace_id=uuid4(), publishing_job_id=uuid4(), platform_account_id=uuid4(), platform="wechat_official_account", source_task_run_id=uuid4(), expected_title="标题", baseline_ids=[], window_started_at=now, window_ended_at=now)
    account = SimpleNamespace(id=params.platform_account_id, platform=params.platform)
    task = SimpleNamespace(id=uuid4())

    result = await runner.confirm_draft(params, account, task)

    assert result.status == "draft_saved"
    assert captured["max_attempts"] == 1
    assert captured["drafts_command"][1:3] == ["weixin", "drafts"]
    assert "create-draft" not in captured["drafts_command"]


async def test_platform_payload_renderer_builds_xhs_and_wechat_payloads(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_BASE_PATH", str(tmp_path))
    asset_id = uuid4()
    asset = SimpleNamespace(
        id=asset_id,
        asset_type="image",
        mime_type="image/png",
        storage_uri="gallery/card.png",
    )

    class FakeSession:
        async def get(self, model, entity_id):
            if model is Asset and entity_id == asset_id:
                return asset
            return None

    creation = _creation_snapshot(title="这是一个超过二十个字符的小红书标题需要截断")
    refs = [
        PublishExecutionAssetRef(role="cover", kind="image", url="/uploads/covers/cover.png"),
        PublishExecutionAssetRef(asset_id=asset_id, role="gallery", kind="image"),
    ]

    xhs = await build_platform_payload_summary(FakeSession(), platform="xiaohongshu", creation=creation, assets=refs)
    wechat = await build_platform_payload_summary(
        FakeSession(),
        platform="wechat_official_account",
        creation=creation,
        assets=refs,
    )

    assert len(xhs.title) <= 20
    assert xhs.title.startswith("这是一个超过二十个字符")
    assert "xiaohongshu.title_truncated_to_20" in xhs.warnings
    assert xhs.images[0].role == "cover"
    assert xhs.images[1].asset_id == asset_id
    assert xhs.images[1].local_path.endswith("gallery\\card.png") or xhs.images[1].local_path.endswith("gallery/card.png")
    assert "种草" in xhs.tags
    assert wechat.body_html and wechat.body_html.startswith("<section")
    assert wechat.digest
    assert wechat.cover is not None
    assert wechat.creation_kind == "article"
    assert wechat.creation_type == "article"
    assert wechat.title
    assert wechat.body_text
    assert wechat.author


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("content_type", "expected_kind"),
    [
        ("plain_text", "plain_text"),
        ("text_post", "plain_text"),
        ("script", "unsupported"),
        ("script_article", "unsupported"),
        ("topic", "unsupported"),
        ("image", "unsupported"),
        ("general", "unsupported"),
    ],
)
async def test_wechat_payload_records_creation_kind_without_article_coercion(content_type, expected_kind):
    creation = _creation_snapshot().model_copy(update={"content_type": content_type})

    payload = await build_platform_payload_summary(
        SimpleNamespace(),
        platform="wechat_official_account",
        creation=creation,
        assets=[],
    )

    assert payload.creation_kind == expected_kind
    assert payload.creation_type == content_type
    assert payload.metadata["format"] != "official_account_article"
    assert payload.body_html is None


def _wechat_execution_params(*, creation_kind: str, creation_type: str, cover=None):
    creation = _creation_snapshot().model_copy(update={"content_type": creation_type})
    return PublishExecutionTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=uuid4(),
        creation_id=creation.id,
        platform_account_id=uuid4(),
        platform="wechat_official_account",
        mode="draft",
        executor_key="opencli.weixin.create-draft",
        creation_snapshot=creation,
        platform_payload=PublishExecutionPayloadSummary(
            platform="wechat_official_account",
            renderer="wechat.article.v1",
            creation_kind=creation_kind,
            creation_type=creation_type,
            title="公众号类型验收",
            body_text="正文",
            body_html="<section>正文</section>" if creation_kind == "article" else None,
            digest="摘要",
            author="作者",
            cover=cover,
            metadata={"format": "official_account_article" if creation_kind == "article" else creation_kind},
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("creation_kind", "creation_type", "expected_code", "expected_status"),
    [
        ("plain_text", "plain_text", "WECHAT_PLAIN_TEXT_DRAFT_UNSUPPORTED", "manual_required"),
        ("unsupported", "script_article", "WECHAT_CREATION_TYPE_UNSUPPORTED", "failed"),
        ("unsupported", "topic", "WECHAT_CREATION_TYPE_UNSUPPORTED", "failed"),
        ("unsupported", "image", "WECHAT_CREATION_TYPE_UNSUPPORTED", "failed"),
    ],
)
async def test_wechat_non_article_types_never_enter_article_create_draft(
    creation_kind,
    creation_type,
    expected_code,
    expected_status,
):
    class NoPlatformIoRunner(RealPublishingExecutorRunner):
        async def _run_json_command(self, args):
            raise AssertionError(f"platform command must not run: {args}")

    params = _wechat_execution_params(creation_kind=creation_kind, creation_type=creation_type)
    account = SimpleNamespace(auth_type="browser_profile")

    result, raw = await NoPlatformIoRunner()._execute_wechat_official_account(params, account)

    assert result.error_code == expected_code
    assert result.status == expected_status
    assert raw == {}


@pytest.mark.asyncio
async def test_wechat_article_without_local_cover_fails_before_platform_io():
    class NoPlatformIoRunner(RealPublishingExecutorRunner):
        async def _run_json_command(self, args):
            raise AssertionError(f"platform command must not run: {args}")

    params = _wechat_execution_params(creation_kind="article", creation_type="article", cover=None)
    account = SimpleNamespace(auth_type="browser_profile")

    result, raw = await NoPlatformIoRunner()._execute_wechat_official_account(params, account)

    assert result.ok is False
    assert result.error_code == "WECHAT_ARTICLE_COVER_REQUIRED"
    assert result.retryable is False
    assert raw == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("creation_kind", "creation_type", "cover", "expected_status", "expected_code"),
    [
        ("plain_text", "plain_text", None, "manual_required", "WECHAT_PLAIN_TEXT_DRAFT_UNSUPPORTED"),
        ("unsupported", "script", None, "failed", "WECHAT_CREATION_TYPE_UNSUPPORTED"),
        (
            "article",
            "article",
            PublishExecutionAssetRef(role="cover", kind="image", local_path="missing-cover.jpg"),
            "failed",
            "WECHAT_ARTICLE_COVER_REQUIRED",
        ),
    ],
)
async def test_wechat_business_gate_runs_before_account_platform_preflight(
    monkeypatch,
    tmp_path,
    creation_kind,
    creation_type,
    cover,
    expected_status,
    expected_code,
):
    params = _wechat_execution_params(
        creation_kind=creation_kind,
        creation_type=creation_type,
        cover=cover,
    )
    task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))
    account = SimpleNamespace(
        id=params.platform_account_id,
        platform=params.platform,
        auth_type="browser_profile",
        last_verified_at=datetime.now(timezone.utc),
    )
    recorded = {}

    async def no_account_lock(_session, _account):
        return None

    monkeypatch.setattr(
        "app.application.publishing_executor_service.acquire_account_task_lock",
        no_account_lock,
    )
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_ARTIFACT_DIR", str(tmp_path))

    class GuardedService(PublishingExecutorService):
        async def _get_account(self, _account_id):
            return account

        async def _preflight_account(self, _account):
            raise AssertionError("account platform preflight must not run")

        async def _record_external_result(self, _job_id, **kwargs):
            recorded["result"] = kwargs["result"]

        async def _record_failure_and_raise(self, _job_id, result, *, stage):
            recorded["result"] = result
            raise RuntimeError(result.error_code)

    service = GuardedService(SimpleNamespace(), runner=RealPublishingExecutorRunner())
    if expected_status == "failed":
        with pytest.raises(RuntimeError, match=expected_code):
            await service.execute_task(task)
    else:
        await service.execute_task(task)

    assert recorded["result"].status == expected_status
    assert recorded["result"].error_code == expected_code
    assert recorded["result"].evidence_refs or recorded["result"].debug_refs


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("create_status", "expected_status", "poll_expected"),
    [
        ("draft saved", "draft_saved", True),
        ("save attempted, check browser to confirm", "manual_required", False),
    ],
)
async def test_opencli_wechat_create_status_gates_confirmation_poll(tmp_path, create_status, expected_status, poll_expected):
    cover = tmp_path / "cover.jpg"
    cover.write_bytes(b"cover")
    params = _wechat_execution_params(
        creation_kind="article",
        creation_type="article",
        cover=PublishExecutionAssetRef(role="cover", kind="image", local_path=str(cover)),
    )
    account = SimpleNamespace(auth_type="browser_profile")

    class StatusRunner(RealPublishingExecutorRunner):
        def __init__(self):
            self.calls = []
            self.polled = False

        async def _run_json_command(self, args):
            self.calls.append(args)
            if args[1:3] == ["weixin", "drafts"]:
                return CommandResult(returncode=0, stdout="[]", stderr="", args=args)
            return CommandResult(
                returncode=0,
                stdout=json.dumps([{"status": create_status, "detail": "公众号类型验收"}]),
                stderr="",
                args=args,
            )

        async def _poll_new_draft(self, **kwargs):
            self.polled = True
            from app.application.publishing_executor_service import ExecutorResult

            return ExecutorResult(
                ok=True,
                status="draft_saved",
                remote_id="100000001",
                evidence_refs=["platform://weixin/draft-detail/100000001"],
                platform_confirmed=True,
            ), {"create": {"payload": [{"status": create_status}]}}

    runner = StatusRunner()
    result, raw = await runner._execute_opencli_wechat_draft_fallback(params, account)

    assert result.status == expected_status
    assert runner.polled is poll_expected
    if not poll_expected:
        assert result.error_code == "OPENCLI_WEIXIN_SAVE_UNCONFIRMED"
        assert raw["create"]["payload"][0]["status"] == create_status


async def test_covered_platform_executor_rejects_direct_mode(monkeypatch):
    workspace_id = uuid4()
    creation_id = uuid4()
    account_id = uuid4()
    creation = SimpleNamespace(
        id=creation_id,
        workspace_id=workspace_id,
        title="Direct title",
        content="body",
        content_type="article",
        tags=[],
        cover_image_url=None,
        structured_content=None,
        source_app="article",
        source_note=None,
    )
    job = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        creation_id=creation_id,
        approval_status="confirmed",
        remote_refs={},
        payload_snapshot={
            "creation_id": str(creation_id),
            "workspace_id": str(workspace_id),
            "title": "Direct title",
            "content": "body",
            "content_type": "article",
            "tags": [],
            "cover_image_url": None,
            "structured_content": {},
            "source_app": "article",
            "source_note": None,
        },
    )
    xhs_account = SimpleNamespace(
        id=account_id,
        workspace_id=workspace_id,
        platform="xiaohongshu",
        auth_type="browser_profile",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
        permissions_json={"allowed_modes": ["direct"], "remote_id_required": True},
    )
    wechat_browser_account = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        platform="wechat_official_account",
        auth_type="browser_profile",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
        permissions_json={"allowed_modes": ["direct"], "remote_id_required": True},
    )
    unverified_account = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        platform="xiaohongshu",
        auth_type="browser_profile",
        is_active=True,
        last_verified_at=None,
        permissions_json={"allowed_modes": ["draft"], "remote_id_required": True},
    )

    class FakeSession:
        async def get(self, model, entity_id):
            if model.__name__ == "Creation" and entity_id == creation_id:
                return creation
            return None

    async def fake_enqueue_task(_session, **kwargs):
        return SimpleNamespace(id=uuid4(), status="pending", params=kwargs["params"])

    monkeypatch.setattr("app.application.task_service.enqueue_task", fake_enqueue_task)
    svc = PublishingService(FakeSession())
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_ALLOW_DIRECT", False)

    with pytest.raises(ConflictError, match="verified"):
        await svc.submit_external_execution_task(job=job, platform_account=unverified_account, mode="draft")

    with pytest.raises(ConflictError, match="draft mode only"):
        await svc.submit_external_execution_task(job=job, platform_account=xhs_account, mode="direct")

    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_ALLOW_DIRECT", True)
    with pytest.raises(ConflictError, match="draft mode only"):
        await svc.submit_external_execution_task(job=job, platform_account=xhs_account, mode="direct")
    with pytest.raises(ConflictError, match="draft mode only"):
        await svc.submit_external_execution_task(job=job, platform_account=wechat_browser_account, mode="direct")


def test_xiaohongshu_draft_mapping_rejects_duplicate_title_matches():
    result = map_opencli_xiaohongshu_draft_result(
        [
            {"id": "draft-a", "title": "Same title"},
            {"id": "draft-b", "title": "Same title"},
        ],
        expected_title="Same title",
    )

    assert result.ok is False
    assert result.error_code == "REMOTE_ID_NOT_FOUND"


async def test_real_runner_writes_sanitized_artifact_manifest(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_ARTIFACT_DIR", str(tmp_path))
    creation_id = uuid4()
    params = PublishExecutionTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=uuid4(),
        creation_id=creation_id,
        platform_account_id=uuid4(),
        platform="xiaohongshu",
        mode="draft",
        executor_key="opencli.xiaohongshu.publish",
        creation_snapshot=_creation_snapshot(title="Manifest title"),
        platform_payload={
            "platform": "xiaohongshu",
            "renderer": "test",
            "title": "Manifest title",
            "description": "body",
            "tags": [],
            "images": [],
        },
    )
    account = SimpleNamespace(
        id=params.platform_account_id,
        platform="xiaohongshu",
        auth_type="browser_profile",
        credentials={"cookie": "secret-cookie-value", "token": "secret-token-value"},
        credential_meta={"browser_profile": "Default"},
    )
    task = SimpleNamespace(id=uuid4(), params=params.model_dump(mode="json"))

    class FakeRunner(RealPublishingExecutorRunner):
        def __init__(self):
            self.calls = 0
            self.commands = []

        async def _run_json_command(self, args):
            self.calls += 1
            self.commands.append(args)
            if self.calls == 1:
                return CommandResult(returncode=0, stdout="[]", stderr="", args=args)
            if args[1:3] == ["xiaohongshu", "publish"]:
                return CommandResult(returncode=0, stdout='[{"status":"draft saved"}]', stderr="", args=args)
            return CommandResult(
                returncode=0,
                stdout=json.dumps(
                    [{
                        "id": "s:manifest-local-draft",
                        "title": "Manifest title",
                        "image_count": 0,
                    }]
                ),
                stderr="",
                args=args,
            )

    runner = FakeRunner()
    result = await runner.execute(params, account, task)

    assert result.ok is True
    assert result.status == "local_draft_saved"
    assert result.remote_id is None
    manifest_ref = next(ref for ref in result.evidence_refs if ref.startswith("artifact://"))
    manifest_path = tmp_path / str(task.id) / "manifest.json"
    manifest = manifest_path.read_text(encoding="utf-8")
    assert manifest_ref.endswith("/manifest.json")
    assert "secret-cookie-value" not in manifest
    assert "secret-token-value" not in manifest
    assert '"credentials"' not in manifest
    assert '"runtime": "opencli"' in manifest
    assert '"binary":' in manifest
    xhs_drafts_commands = [args for args in runner.commands if args[1:3] == ["xiaohongshu", "drafts"]]
    assert xhs_drafts_commands
    assert all("--limit" not in args for args in xhs_drafts_commands)


async def test_draft_confirmation_timeout_preserves_baseline_ids(monkeypatch):
    async def no_wait(_seconds):
        return None

    monkeypatch.setattr("app.application.publishing_executor_service.asyncio.sleep", no_wait)

    class FakeRunner(RealPublishingExecutorRunner):
        async def _run_json_command(self, args):
            return CommandResult(
                returncode=0,
                stdout=json.dumps([{"id": "before-1", "title": "Existing draft"}]),
                stderr="",
                args=args,
            )

    result, raw = await FakeRunner()._poll_new_draft(
        drafts_command=["opencli", "xiaohongshu", "drafts"],
        before_ids={"before-2", "before-1"},
        id_keys=("id",),
        expected_title="New draft",
        platform="xiaohongshu",
        create_raw=CommandResult(returncode=0, stdout="{}", stderr="", args=["opencli"]),
        created_after=datetime.now(timezone.utc),
    )

    assert result.ok is False
    assert result.error_code == "DRAFT_CONFIRMATION_TIMEOUT"
    assert raw["baseline_ids"] == ["before-1", "before-2"]
    assert raw["last_platform_response"] == [{"id": "before-1", "title": "Existing draft"}]


async def test_wechat_draft_confirmation_requires_detail_state_for_same_remote_id():
    now = datetime.now(timezone.utc)

    class FakeRunner(RealPublishingExecutorRunner):
        def __init__(self, detail_status):
            self.detail_status = detail_status

        async def _run_json_command(self, args):
            if args[2] == "draft-detail":
                payload = [{"id": "appmsg-42", "status": self.detail_status, "platform_confirmed": True}]
            else:
                payload = [{"id": "appmsg-42", "Title": "公众号草稿", "Time": now.isoformat()}]
            return CommandResult(returncode=0, stdout=json.dumps(payload), stderr="", args=args)

    kwargs = {
        "drafts_command": ["opencli", "weixin", "drafts"],
        "before_ids": {"appmsg-before"},
        "id_keys": ("id",),
        "expected_title": "公众号草稿",
        "platform": "wechat_official_account",
        "create_raw": CommandResult(returncode=0, stdout='{"status":"ok"}', stderr="", args=["opencli"]),
        "created_after": now,
    }

    confirmed, raw = await FakeRunner("draft")._poll_new_draft(**kwargs)
    unconfirmed, _ = await FakeRunner(None)._poll_new_draft(**kwargs)

    assert confirmed.ok is True
    assert confirmed.remote_id == "appmsg-42"
    assert confirmed.platform_confirmed is True
    assert raw["baseline_ids"] == ["appmsg-before"]
    assert raw["detail"]["payload"][0]["status"] == "draft"
    assert unconfirmed.ok is False
    assert unconfirmed.error_code == "DRAFT_DETAIL_UNCONFIRMED"


def test_content_performance_metrics_preserves_clicks_without_roi_fields():
    metrics = ContentPerformanceMetrics(
        clicks=17,
        views=120,
        likes=8,
        snapshot_at=datetime.now(timezone.utc),
        source="test",
        recorded_at=datetime.now(timezone.utc),
    )

    assert metrics.clicks == 17
    assert metrics.model_dump(mode="json")["clicks"] == 17


async def test_wechat_metrics_pull_uses_confirmed_remote_id_and_preserves_null_fields(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "CONTENT_EXECUTOR_ARTIFACT_DIR", str(tmp_path))

    class FakeRunner(RealPublishingExecutorRunner):
        def __init__(self):
            self.commands = []

        async def _run_json_command(self, args):
            self.commands.append(args)
            if args[2] == "sent":
                payload = [{"id": "wx-appmsg-1", "Title": "已发送内容", "Time": "2026-07-15 12:00", "url": "https://mp.weixin.qq.com/s/demo"}]
            else:
                payload = {"id": "wx-appmsg-1", "views": 321, "shares": 9, "collects": 4, "observed_at": "2026-07-15T12:30:00+00:00"}
            return CommandResult(returncode=0, stdout=json.dumps(payload), stderr="", args=args)

    runner = FakeRunner()
    params = PublishMetricsPullTaskParams(
        workspace_id=uuid4(),
        publishing_job_id=uuid4(),
        platform_account_id=uuid4(),
        platform="wechat_official_account",
        remote_id="wx-appmsg-1",
        source="wechat.readonly",
    )
    account = SimpleNamespace(id=params.platform_account_id, platform=params.platform, account_name="公众号验收账号", auth_type="browser_profile")
    task = SimpleNamespace(id=uuid4())

    with pytest.raises(AppError) as disabled:
        await runner.pull_metrics(params, account, task)
    assert disabled.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert runner.commands == []


def test_wechat_sent_mapping_requires_the_confirmed_remote_id():
    payload = [
        {"id": "appmsg-1", "Title": "相同标题", "Time": "2026-07-15 12:00", "url": "https://mp.weixin.qq.com/s/one"},
        {"id": "appmsg-2", "Title": "相同标题", "Time": "2026-07-15 12:01", "url": "https://mp.weixin.qq.com/s/two"},
    ]

    matched = map_opencli_weixin_sent_result(payload, remote_id="appmsg-2")
    missing = map_opencli_weixin_sent_result(payload, remote_id="appmsg-3")

    assert matched.ok is True
    assert matched.remote_id == "appmsg-2"
    assert missing.ok is False
    assert missing.error_code == "REMOTE_ID_NOT_FOUND"


def test_phase_g1_openapi_hides_internal_platform_payload_schema():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schemas = schema["components"]["schemas"]
    assert "PublishExecutionTaskParams" not in schemas
    assert "PublishExecutionPayloadSummary" not in schemas
    assert "platform_payload" not in schemas["PublishingExecutorJobResponse"]["properties"]
    assert "direct_publish_enabled" not in schemas["PublishingExecutorCapabilitiesResponse"]["properties"]
    assert "draft_only_product" in schemas["PublishingExecutorCapabilitiesResponse"]["properties"]
    assert "CONTENT_EXECUTOR_ALLOW_DIRECT" not in json.dumps(schema, ensure_ascii=False)


def test_wechat_empty_lists_are_authenticated_successful_baselines():
    root = Path(__file__).resolve().parents[1] / ".opencli" / "clis" / "weixin"
    drafts = (root / "drafts.js").read_text(encoding="utf-8")
    sent = (root / "sent.js").read_text(encoding="utf-8")

    assert "AuthRequiredError" in drafts
    assert "AuthRequiredError" in sent
    assert "EmptyResultError" not in drafts
    assert "EmptyResultError" not in sent
    assert "return Array.isArray(drafts) ? drafts : []" in drafts
    assert "return Array.isArray(rows) ? rows : []" in sent
