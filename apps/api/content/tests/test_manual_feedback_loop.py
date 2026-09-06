from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import httpx
from fastapi import FastAPI
from pydantic import ValidationError

from app.api import publish as publish_api
from app.api import publishing_executors as publishing_executors_api
from app.application.platform_metrics_catalog import (
    SHIPPED_PLATFORM_LABELS,
    applicable_metrics,
    get_catalog_definition,
    list_catalog_definitions,
    normalize_platform_key,
)
from app.application.platform_automation import raise_platform_automation_disabled
from app.application.publishing_service import PublishingService
from app.exceptions import AppError, ConflictError, register_exception_handlers
from app.schemas.publish import _public_remote_refs
from app.schemas.publish import PublishJobMetricsUpdate
from app.schemas.publishing_executor import ExternalExecutionRef


class _Session:
    async def flush(self):
        return None


def _job_with_external(external: ExternalExecutionRef):
    return SimpleNamespace(
        id=uuid4(),
        remote_refs={"external_execution": external.model_dump(mode="json")},
        last_error={"message": "historical safe error"},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("draft_status", ["draft_saved", "local_draft_saved"])
async def test_user_confirmation_preserves_draft_fact_and_needs_no_remote_id(draft_status):
    kwargs = {
        "platform": "xiaohongshu",
        "mode": "draft",
        "status": draft_status,
        "evidence_refs": ["artifact://server-only"],
        "task_run_id": uuid4(),
    }
    if draft_status == "draft_saved":
        kwargs["remote_id"] = "platform-draft-id"
    else:
        kwargs.update(
            confirmation_scope="same_profile_local",
            local_draft_id="s:server-only-local-key",
        )
    job = _job_with_external(ExternalExecutionRef(**kwargs))
    service = PublishingService(_Session())
    service.get_job = AsyncMock(return_value=job)
    service._refresh_compat_fields = AsyncMock()
    actor_id = uuid4()

    result = await service.confirm_user_sent(job.id, actor_user_id=actor_id)

    assert result is job
    external = ExternalExecutionRef.model_validate(job.remote_refs["external_execution"])
    assert external.status == "user_confirmed_sent"
    assert external.draft_status == draft_status
    assert external.user_confirmation.actor_user_id == actor_id
    assert external.task_run_id is not None
    assert external.evidence_refs == ["artifact://server-only"]
    if draft_status == "local_draft_saved":
        assert external.remote_id is None


@pytest.mark.asyncio
async def test_user_confirmation_is_idempotent_and_keeps_first_actor_and_time():
    first_actor = uuid4()
    first_time = datetime.now(timezone.utc)
    job = _job_with_external(
        ExternalExecutionRef(
            platform="xiaohongshu",
            mode="draft",
            status="user_confirmed_sent",
            draft_status="local_draft_saved",
            confirmation_scope="same_profile_local",
            local_draft_id="s:server-only-local-key",
            user_confirmation={"actor_user_id": first_actor, "confirmed_at": first_time},
        )
    )
    service = PublishingService(_Session())
    service.get_job = AsyncMock(return_value=job)
    service._refresh_compat_fields = AsyncMock()

    await service.confirm_user_sent(job.id, actor_user_id=uuid4())

    audit = job.remote_refs["external_execution"]["user_confirmation"]
    assert str(audit["actor_user_id"]) == str(first_actor)
    assert datetime.fromisoformat(str(audit["confirmed_at"])) == first_time
    service._refresh_compat_fields.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["submitted", "running", "manual_required", "failed", "completed"])
async def test_user_confirmation_rejects_non_draft_and_historical_completed_states(status):
    kwargs = {"platform": "xiaohongshu", "mode": "draft", "status": status}
    if status == "completed":
        kwargs["remote_id"] = "historical-public-id"
    job = _job_with_external(ExternalExecutionRef(**kwargs))
    service = PublishingService(_Session())
    service.get_job = AsyncMock(return_value=job)
    service._refresh_compat_fields = AsyncMock()

    with pytest.raises(ConflictError):
        await service.confirm_user_sent(job.id, actor_user_id=uuid4())


def test_public_projection_exposes_safe_confirmation_only():
    actor_id = uuid4()
    public = _public_remote_refs(
        {
            "external_execution": ExternalExecutionRef(
                platform="xiaohongshu",
                mode="draft",
                status="user_confirmed_sent",
                draft_status="local_draft_saved",
                confirmation_scope="same_profile_local",
                local_draft_id="s:private",
                remote_url="https://private.example/dashboard",
                evidence_refs=["artifact://private"],
                user_confirmation={
                    "actor_user_id": actor_id,
                    "confirmed_at": datetime.now(timezone.utc),
                },
            ).model_dump(mode="json")
        }
    )
    serialized = repr(public)
    assert public["external_execution"]["status"] == "user_confirmed_sent"
    assert public["external_execution"]["draft_status"] == "local_draft_saved"
    assert public["external_execution"]["evidence_available"] is True
    assert "confirmed_at" in public["external_execution"]["user_confirmation"]
    assert str(actor_id) not in serialized
    for private_value in ("s:private", "private.example", "artifact://private"):
        assert private_value not in serialized


def test_legacy_product_routes_return_stable_gone_error():
    with pytest.raises(AppError) as exc_info:
        raise_platform_automation_disabled()
    assert exc_info.value.status_code == 410
    assert exc_info.value.code == "PLATFORM_AUTOMATION_DISABLED"


@pytest.mark.asyncio
async def test_every_disabled_http_route_returns_410_without_touching_task_storage(monkeypatch):
    class NoTaskDB:
        def add(self, _value):
            raise AssertionError("disabled routes must not create TaskRun rows")

        async def execute(self, _statement):
            raise AssertionError("disabled routes must not query or write TaskRun rows")

        async def commit(self):
            raise AssertionError("disabled routes must not commit TaskRun rows")

    async def authenticated(_db, _request):
        return SimpleNamespace(id=uuid4())

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(publishing_executors_api.router, prefix="/api/v1")
    app.dependency_overrides[publishing_executors_api.get_db] = lambda: NoTaskDB()
    monkeypatch.setattr(publishing_executors_api, "get_request_user", authenticated)
    task_id = uuid4()
    requests = (
        ("post", f"/api/v1/publishing-executors/jobs/{task_id}/sync-metrics", None),
        ("post", f"/api/v1/publishing-executors/jobs/{task_id}/confirm-draft", None),
        ("post", f"/api/v1/publishing-executors/jobs/{task_id}/restart-poll", None),
        (
            "post",
            f"/api/v1/publishing-executors/jobs/{task_id}/confirm-public-candidate",
            {"public_url": "https://example.invalid/public"},
        ),
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        for method, path, payload in requests:
            response = await client.request(method, path, json=payload)
            assert response.status_code == 410
            assert response.json()["error"]["code"] == "PLATFORM_AUTOMATION_DISABLED"


def test_backend_catalog_exactly_covers_shipped_labels_and_aliases_once():
    definitions = list_catalog_definitions()
    assert len(definitions) == 13
    assert tuple(item.shipped_label for item in definitions) == SHIPPED_PLATFORM_LABELS
    assert len({item.shipped_label for item in definitions}) == 13
    for label in SHIPPED_PLATFORM_LABELS:
        assert get_catalog_definition(label).shipped_label == label


@pytest.mark.parametrize(
    ("alias", "canonical"),
    (
        ("wechat_gzh", "wechat_official_account"),
        ("wechat_official_account", "wechat_official_account"),
        ("wechat_video", "wechat_channels"),
        ("wechat_channels", "wechat_channels"),
        ("x_twitter", "x"),
        ("x", "x"),
        ("instagram_carousel", "instagram"),
        ("instagram", "instagram"),
        ("youtube_shorts", "youtube"),
        ("youtube", "youtube"),
    ),
)
def test_backend_catalog_aliases_have_one_canonical_resolution(alias, canonical):
    assert normalize_platform_key(alias) == canonical


def test_backend_catalog_separates_content_types_and_provisional_or_unsupported_fields():
    linkedin_post = {field.key for field in applicable_metrics("linkedin", "post")}
    linkedin_article = applicable_metrics("linkedin", "article")
    assert "impressions" in linkedin_post
    assert linkedin_article == ()
    with pytest.raises(ValueError, match="Unsupported content type"):
        applicable_metrics("instagram_carousel", "story")
    assert all(
        field.requiredness == "provisional" and field.mapping_target is None
        for field in applicable_metrics("douyin", "video")
    )
    discord = get_catalog_definition("discord")
    assert applicable_metrics("discord", "text_post") == ()
    assert "服务器级" in str(discord.unsupported_reason)


def test_generated_openapi_contains_manual_feedback_contract():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    assert "/api/v1/publishing-executors/metrics-catalog" in schema["paths"]
    assert "/api/v1/publishing-jobs/{job_id}/confirm-sent" in schema["paths"]
    metrics = schema["components"]["schemas"]["PublishJobMetricsUpdate"]["properties"]
    for field in (
        "platform_key",
        "content_type_key",
        "snapshot_at",
        "content_performance",
        "unavailable_fields",
        "source_reference",
        "evidence_asset_id",
    ):
        assert field in metrics
    assert "user_confirmed_sent" in json.dumps(schema, ensure_ascii=False)


@pytest.mark.parametrize(
    "unsafe_reference",
    (
        "https://creator.example.com/private/dashboard?token=secret",
        "//creator.example.xyz/private/dashboard",
        "http://localhost:18081/private/dashboard",
        "http://127.0.0.1:18001/private/dashboard",
        "http://[::1]:8000/private/dashboard",
        "file://C:/private/evidence.png",
        "C:\\private\\evidence.png",
        "/private/dashboard",
        "www.example.com/private",
        "creator.example.cn/dashboard",
        "creator.example.xyz/dashboard",
    ),
)
def test_manual_metrics_request_rejects_url_like_source_references(unsafe_reference):
    with pytest.raises(ValidationError, match="description, not a URL"):
        PublishJobMetricsUpdate(
            platform_key="xiaohongshu",
            snapshot_at=datetime.now(timezone.utc),
            source="manual",
            source_reference=unsafe_reference,
            content_performance={"likes": 1},
        )


@pytest.mark.asyncio
async def test_manual_metrics_http_api_rejects_private_source_url_before_service_write():
    class NoWriteDB:
        async def commit(self):
            raise AssertionError("invalid source_reference must not reach a service write")

    app = FastAPI()
    app.include_router(publish_api.publishing_jobs_router, prefix="/api/v1")
    app.dependency_overrides[publish_api.get_db] = lambda: NoWriteDB()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.patch(
            f"/api/v1/publishing-jobs/{uuid4()}/metrics",
            json={
                "platform_key": "xiaohongshu",
                "content_type_key": "image_note",
                "snapshot_at": datetime.now(timezone.utc).isoformat(),
                "source": "manual",
                "source_reference": "http://localhost:18081/private/dashboard?token=secret",
                "content_performance": {"likes": 1},
            },
        )

    assert response.status_code == 422
    assert "source_reference must be a description" in response.text


def test_public_projection_omits_unsafe_legacy_source_reference():
    public = _public_remote_refs(
        {
            "actual_metrics": {
                "source_reference": "https://top-level.example/private",
                "content_performance_history": [
                    {
                        "views": 12,
                        "source_reference": "https://legacy.example/private",
                        "legacy_location": "http://127.0.0.1:18081/private",
                    }
                ],
                "manual_snapshot": {
                    "platform_key": "xiaohongshu",
                    "content_type_key": "image_note",
                    "snapshot_at": datetime.now(timezone.utc).isoformat(),
                    "source_reference": "https://private.example.com/dashboard?token=secret",
                }
            }
        }
    )
    serialized = repr(public)
    assert "source_reference" not in serialized
    assert "private" not in serialized


@pytest.mark.parametrize("counter", ("impressions", "interactions"))
def test_catalog_request_rejects_generic_top_level_counter_bypass(counter):
    with pytest.raises(ValidationError):
        PublishJobMetricsUpdate(
            platform_key="xiaohongshu",
            snapshot_at=datetime.now(timezone.utc),
            source="manual",
            content_performance={"likes": 1},
            **{counter: 123},
        )


def _user_confirmed_job():
    return SimpleNamespace(
        id=uuid4(),
        workspace_id=uuid4(),
        approval_status="confirmed",
        remote_refs={
            "external_execution": ExternalExecutionRef(
                platform="xiaohongshu",
                mode="draft",
                status="user_confirmed_sent",
                draft_status="local_draft_saved",
                confirmation_scope="same_profile_local",
                local_draft_id="s:private",
                user_confirmation={
                    "actor_user_id": uuid4(),
                    "confirmed_at": datetime.now(timezone.utc),
                },
            ).model_dump(mode="json")
        },
        last_error=None,
    )


def _manual_service(job):
    service = PublishingService(_Session())
    service.get_job = AsyncMock(return_value=job)
    service._bound_prediction_for_metrics = AsyncMock(
        return_value=SimpleNamespace(
            id=uuid4(),
            profile="lightgbm_fast",
            mode="lightgbm",
        )
    )
    service._refresh_compat_fields = AsyncMock()
    service._update_kol_avg_roi = AsyncMock()
    return service


@pytest.mark.asyncio
async def test_unsupported_prediction_platform_returns_business_conflict_not_500():
    job = _user_confirmed_job()
    service = _manual_service(job)
    service._bound_prediction_for_metrics = AsyncMock(
        side_effect=ValueError("Unsupported Oransim platform: wechat_official_account")
    )
    data = PublishJobMetricsUpdate(
        platform_key="wechat_official_account",
        content_type_key="article",
        snapshot_at=datetime.now(timezone.utc),
        source="manual",
        content_performance={"reading_users": 10, "reading_count": 20},
    )

    with pytest.raises(ConflictError, match="Unsupported Oransim platform"):
        await service._update_manual_catalog_snapshot(job, data, actor_user_id=uuid4())


@pytest.mark.asyncio
async def test_zero_cost_manual_snapshot_is_stored_without_inventing_roi(monkeypatch):
    job = _user_confirmed_job()
    service = _manual_service(job)
    refresh = AsyncMock()
    monkeypatch.setattr(
        "app.application.strategy_simulation_service.StrategyLearningService.refresh_for_job",
        refresh,
    )
    snapshot_at = datetime.now(timezone.utc)
    data = PublishJobMetricsUpdate(
        platform_key="xiaohongshu",
        content_type_key="image_note",
        snapshot_at=snapshot_at,
        source="manual",
        cost=0,
        content_performance={"likes": 0, "comments": 3, "collects": 2},
    )

    await service.update_job_metrics(job.id, data, actor_user_id=uuid4())

    actual = job.remote_refs["actual_metrics"]
    assert actual["platform_key"] == "xiaohongshu"
    assert actual["cost"] == 0
    assert actual["revenue"] is None
    assert actual["conversions"] is None
    assert actual["content_performance"]["likes"] == 0
    context = actual["content_performance"]["engagement_rate_context"]
    assert context["currency"] == "CNY"
    assert context["timezone"] == "Asia/Shanghai"
    assert context["exchange_rate_to_cny"] == 1.0
    assert context["attribution_window_days"] == 14
    assert context["observation_source"] == "manual"
    assert "impressions" not in actual
    assert "interactions" not in actual
    service._update_kol_avg_roi.assert_awaited_once()
    refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_required_visible_metrics_accept_explicit_unavailable_and_aliases(monkeypatch):
    job = _user_confirmed_job()
    service = _manual_service(job)
    monkeypatch.setattr(
        "app.application.strategy_simulation_service.StrategyLearningService.refresh_for_job",
        AsyncMock(),
    )
    data = PublishJobMetricsUpdate(
        platform_key="x_twitter",
        content_type_key="post",
        snapshot_at=datetime.now(timezone.utc),
        source="manual",
        content_performance={"impressions": 100, "likes": 5, "replies": 0},
        unavailable_fields={"reposts": "平台未提供"},
    )

    await service.update_job_metrics(job.id, data, actor_user_id=uuid4())

    actual = job.remote_refs["actual_metrics"]
    assert actual["platform_key"] == "x"
    assert actual["impressions"] == 100
    assert actual["manual_snapshot"]["unavailable_fields"] == {"reposts": "平台未提供"}


@pytest.mark.asyncio
async def test_catalog_compatibility_counters_are_derived_only_from_explicit_mappings(monkeypatch):
    job = _user_confirmed_job()
    service = _manual_service(job)
    monkeypatch.setattr(
        "app.application.strategy_simulation_service.StrategyLearningService.refresh_for_job",
        AsyncMock(),
    )
    data = PublishJobMetricsUpdate(
        platform_key="instagram_carousel",
        content_type_key="carousel",
        snapshot_at=datetime.now(timezone.utc),
        source="manual",
        content_performance={
            "views": 100,
            "reach": 80,
            "likes": 5,
            "comments": 2,
            "total_interactions": 9,
        },
    )

    await service.update_job_metrics(job.id, data, actor_user_id=uuid4())

    actual = job.remote_refs["actual_metrics"]
    assert actual["content_performance"]["instagram_action_total"] == 9
    assert actual["manual_snapshot"]["content_performance"] == {
        "views": 100,
        "reach": 80,
        "likes": 5,
        "comments": 2,
        "instagram_action_total": 9,
    }
    assert "impressions" not in actual


@pytest.mark.asyncio
async def test_service_rejects_constructed_catalog_counter_bypass_before_storage():
    job = _user_confirmed_job()
    service = _manual_service(job)
    data = PublishJobMetricsUpdate.model_construct(
        platform_key="xiaohongshu",
        content_type_key="image_note",
        snapshot_at=datetime.now(timezone.utc),
        published_at=None,
        source="manual",
        content_performance={"likes": 1},
        unavailable_fields={},
        source_reference=None,
        evidence_asset_id=None,
        cost=None,
        revenue=None,
        conversions=None,
        impressions=123,
        interactions=None,
    )

    with pytest.raises(ConflictError, match="derive impressions"):
        await service.update_job_metrics(job.id, data, actor_user_id=uuid4())
    assert "actual_metrics" not in job.remote_refs


@pytest.mark.asyncio
async def test_manual_snapshot_is_monotonic_and_equal_payload_is_idempotent(monkeypatch):
    job = _user_confirmed_job()
    service = _manual_service(job)
    refresh = AsyncMock()
    monkeypatch.setattr(
        "app.application.strategy_simulation_service.StrategyLearningService.refresh_for_job",
        refresh,
    )
    snapshot_at = datetime.now(timezone.utc)
    data = PublishJobMetricsUpdate(
        platform_key="xiaohongshu",
        snapshot_at=snapshot_at,
        source="manual",
        content_performance={"likes": 1},
    )
    actor = uuid4()
    await service.update_job_metrics(job.id, data, actor_user_id=actor)
    recorded_at = job.remote_refs["actual_metrics"]["manual_snapshot"]["recorded_at"]

    await service.update_job_metrics(job.id, data, actor_user_id=uuid4())
    assert job.remote_refs["actual_metrics"]["manual_snapshot"]["recorded_at"] == recorded_at
    assert refresh.await_count == 1

    older = data.model_copy(update={"snapshot_at": snapshot_at.replace(year=snapshot_at.year - 1)})
    with pytest.raises(ConflictError, match="older"):
        await service.update_job_metrics(job.id, older, actor_user_id=actor)

    conflicting = data.model_copy(update={"content_performance": {"likes": 2}})
    with pytest.raises(ConflictError, match="different"):
        await service.update_job_metrics(job.id, conflicting, actor_user_id=actor)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "platform,values,error",
    [
        ("xiaohongshu", {"unknown": 1}, "Unknown"),
        ("xiaohongshu", {"likes": -1}, "negative"),
        ("douyin", {"views": 1}, "Provisional"),
    ],
)
async def test_manual_snapshot_rejects_unknown_negative_and_provisional_fields(platform, values, error):
    job = _user_confirmed_job()
    service = _manual_service(job)
    data = PublishJobMetricsUpdate(
        platform_key=platform,
        snapshot_at=datetime.now(timezone.utc),
        source="manual",
        content_performance=values,
    )
    with pytest.raises(ConflictError, match=error):
        await service.update_job_metrics(job.id, data, actor_user_id=uuid4())


@pytest.mark.asyncio
async def test_manual_snapshot_preserves_automatic_content_performance_history(monkeypatch):
    job = _user_confirmed_job()
    job.remote_refs["actual_metrics"] = {
        "content_performance": {
            "views": 99,
            "snapshot_at": datetime.now(timezone.utc).isoformat(),
            "source": "external:historical",
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
    }
    service = _manual_service(job)
    monkeypatch.setattr(
        "app.application.strategy_simulation_service.StrategyLearningService.refresh_for_job",
        AsyncMock(),
    )
    data = PublishJobMetricsUpdate(
        platform_key="xiaohongshu",
        snapshot_at=datetime.now(timezone.utc),
        source="manual",
        content_performance={"likes": 4},
    )

    await service.update_job_metrics(job.id, data, actor_user_id=uuid4())

    history = job.remote_refs["actual_metrics"]["content_performance_history"]
    assert history[0]["source"] == "external:historical"
    assert history[0]["views"] == 99
