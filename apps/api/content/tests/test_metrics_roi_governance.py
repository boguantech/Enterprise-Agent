from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import httpx
from fastapi import FastAPI
from pydantic import ValidationError

from app.application.platform_metrics_catalog import (
    derive_content_engagement_rate,
    engagement_rate_rule,
    list_catalog_definitions,
    normalize_raw_metric_fields,
)
from app.application.report_service import ReportService
from app.application.task_service import enqueue_task
from app.application.strategy_simulation_service import (
    StrategyLearningService,
    _metrics_are_mature,
    compute_actual_roi_from_metrics,
)
from app.main import app
from app.api import publish as publish_api
from app.api import publishing_executors as publishing_executors_api
from app.exceptions import AppError
from app.schemas.publish import PublishJobMetricsUpdate
from app.schemas.publishing_executor import ContentPerformanceMetrics


def test_catalog_contract_freezes_named_rules_aliases_and_no_generic_default():
    assert len(list_catalog_definitions()) == 13
    instagram = engagement_rate_rule("instagram_carousel", "carousel")
    assert instagram is not None
    assert instagram.rate_key == "instagram_carousel_engagement_rate"
    assert instagram.rate_family == "exposure_action_rate"
    assert instagram.rule_version == "2026-08-10.v1"
    assert instagram.numerator_fields == ("instagram_action_total",)
    assert instagram.denominator_field == "reach"
    assert instagram.unavailable_reason == "required_rate_fields_unavailable"

    linkedin = engagement_rate_rule("linkedin", "post")
    assert linkedin is not None
    assert linkedin.rate_family == "exposure_action_rate"

    normalized = normalize_raw_metric_fields(
        "instagram_carousel",
        "carousel",
        {"total_interactions": 12, "reach": 40},
    )
    assert normalized == {"instagram_action_total": 12, "reach": 40}
    assert engagement_rate_rule("xiaohongshu", "image_note") is None


def test_instagram_total_interactions_is_ingest_only_and_canonical_dto_forbids_it():
    normalized = normalize_raw_metric_fields(
        "instagram_carousel", "carousel", {"total_interactions": 12, "reach": 40}
    )
    assert normalized == {"instagram_action_total": 12, "reach": 40}
    assert "total_interactions" not in normalized
    with pytest.raises(ValidationError, match="extra_forbidden"):
        ContentPerformanceMetrics(
            total_interactions=12,
            snapshot_at=datetime.now(timezone.utc),
            source="manual",
            recorded_at=datetime.now(timezone.utc),
        )
    serialized = ContentPerformanceMetrics(
        instagram_action_total=12,
        snapshot_at=datetime.now(timezone.utc),
        source="manual",
        recorded_at=datetime.now(timezone.utc),
    ).model_dump(mode="json")
    assert "instagram_action_total" in serialized
    assert "total_interactions" not in serialized


def test_instagram_canonical_and_alias_conflict_is_rejected_at_ingest():
    with pytest.raises(ValueError, match="Conflicting aliases"):
        normalize_raw_metric_fields(
            "instagram_carousel",
            "carousel",
            {"instagram_action_total": 12, "total_interactions": 13, "reach": 40},
        )


@pytest.mark.asyncio
async def test_catalog_api_redacts_instagram_ingest_only_alias(monkeypatch):
    monkeypatch.setattr(
        publishing_executors_api,
        "get_request_user",
        AsyncMock(return_value=object()),
    )
    response = await publishing_executors_api.get_platform_metrics_catalog(
        SimpleNamespace(), SimpleNamespace()
    )
    instagram = next(entry for entry in response.entries if entry.canonical_platform == "instagram")
    aliases = {
        alias
        for fields in instagram.metrics_by_content_type.values()
        for field in fields
        for alias in field.raw_field_aliases
    }
    assert "total_interactions" not in aliases


def test_engagement_rate_never_zero_fills_or_uses_views_as_a_default_denominator():
    rate, context = derive_content_engagement_rate(
        "linkedin",
        "post",
        {"clicks": 2, "reactions": 3, "comments": 1, "reshares": 0, "views": 100},
    )
    assert rate is None
    assert context["unavailable_reason"] == "denominator_field_missing"
    assert context["missing_fields"] == ["impressions"]

    rate, context = derive_content_engagement_rate(
        "linkedin",
        "post",
        {
            "clicks": float("nan"),
            "reactions": 3,
            "comments": 1,
            "reshares": 0,
            "impressions": 100,
        },
    )
    assert rate is None
    assert context["unavailable_reason"] == "raw_rate_fields_invalid"


@pytest.mark.parametrize("legacy_field", ("interactions", "total_interactions", "actual_interactions"))
def test_old_aggregate_submission_is_stable_extra_forbidden_422_contract(legacy_field):
    payload = {
        "source": "manual",
        "published_at": datetime.now(timezone.utc),
        "cost": 10,
        "revenue": 20,
        legacy_field: 4,
    }
    with pytest.raises(ValidationError) as exc_info:
        PublishJobMetricsUpdate(**payload)
    error = exc_info.value.errors()[0]
    assert error["loc"] == (legacy_field,)
    assert error["type"] == "extra_forbidden"

    request_schema = app.fastapi_app.openapi()["components"]["schemas"]["PublishJobMetricsUpdate"]
    assert request_schema["additionalProperties"] is False
    for retired in ("interactions", "total_interactions", "actual_interactions"):
        assert retired not in request_schema["properties"]


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy_field", ("interactions", "total_interactions", "actual_interactions"))
async def test_old_aggregate_http_submission_returns_422_before_service_write(legacy_field):
    class NoWriteDB:
        async def commit(self):
            raise AssertionError("invalid aggregate input must not reach a service write")

    api = FastAPI()
    api.include_router(publish_api.publishing_jobs_router, prefix="/api/v1")
    api.dependency_overrides[publish_api.get_db] = lambda: NoWriteDB()
    transport = httpx.ASGITransport(app=api)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.patch(
            f"/api/v1/publishing-jobs/{uuid.uuid4()}/metrics",
            json={
                "source": "manual",
                "published_at": datetime.now(timezone.utc).isoformat(),
                "cost": 10,
                "revenue": 20,
                legacy_field: 4,
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "extra_forbidden"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task_type",
    (
        "publish.external.publish.poll",
        "publish.external.metrics.pull",
        "publish.external.draft.confirm",
    ),
)
async def test_legacy_automation_enqueue_guard_rejects_before_task_storage(task_type):
    class NoTaskDB:
        def add(self, _value):
            raise AssertionError("disabled automation must not create a TaskRun")

        async def execute(self, _statement):
            raise AssertionError("disabled automation must not query TaskRun storage")

    with pytest.raises(AppError) as exc_info:
        await enqueue_task(NoTaskDB(), task_type=task_type)

    assert exc_info.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert exc_info.value.status_code == 410


@pytest.mark.asyncio
async def test_legacy_metrics_worker_entrypoint_fails_closed_without_snapshot_write():
    """A queued legacy task must fail before the handler can touch Metrics state."""

    class NoWriteSession:
        def __getattr__(self, name):
            raise AssertionError(f"disabled metrics task touched session via {name}")

    from app.application.task_service import _handle_publish_external_metrics_pull

    task = type("LegacyTask", (), {"task_type": "publish.external.metrics.pull"})()
    with pytest.raises(AppError) as exc_info:
        await _handle_publish_external_metrics_pull(NoWriteSession(), task)

    assert exc_info.value.code == "PLATFORM_AUTOMATION_DISABLED"
    assert exc_info.value.status_code == 410


def test_roi_learning_requires_direct_attribution_and_ignores_conversion_estimate():
    assert compute_actual_roi_from_metrics(
        {
            "actual_spend_cny": 500,
            "direct_attributed_net_revenue_cny": 1200,
            "revenue_attribution": "direct_attribution",
            "currency": "CNY",
            "timezone": "Asia/Shanghai",
            "exchange_rate_to_cny": 1,
            "conversions": 99,
        },
        conv_value_cny=999,
    ) == 1.4
    with pytest.raises(ValueError, match="Direct-attributed"):
        compute_actual_roi_from_metrics(
            {
                "actual_spend_cny": 300,
                "revenue_attribution": "conversion_estimate",
                "currency": "CNY",
                "timezone": "Asia/Shanghai",
                "exchange_rate_to_cny": 1,
                "conversions": 12,
            },
            conv_value_cny=50,
        )
    with pytest.raises(ValueError):
        compute_actual_roi_from_metrics(
            {"cost": 500, "revenue": 1200, "revenue_attribution": "direct_attribution"},
            conv_value_cny=None,
        )


def test_maturity_requires_frozen_manual_snapshot_metadata():
    sent_at = datetime(2026, 7, 1, tzinfo=timezone.utc)
    observed_at = sent_at + timedelta(days=14)
    job = type(
        "Job",
        (),
        {
            "sent_at": sent_at,
            "remote_refs": {
                "external_execution": {
                    "status": "user_confirmed_sent",
                    "user_confirmation": {"confirmed_at": sent_at.isoformat()},
                }
            },
        },
    )()
    metrics = {
        "source": "manual",
        "attribution_window_days": 14,
        "matures_at": observed_at.isoformat(),
        "manual_snapshot": {
            "snapshot_id": str(uuid.uuid4()),
            "snapshot_at": observed_at.isoformat(),
        },
    }
    assert _metrics_are_mature(job, metrics) is True
    assert _metrics_are_mature(job, {k: v for k, v in metrics.items() if k != "matures_at"}) is False
    assert _metrics_are_mature(job, {**metrics, "source": "synthetic"}) is False


def test_latest_cumulative_dedup_and_platform_content_thresholds():
    workspace_id = uuid.uuid4()
    offer_id = uuid.uuid4()
    observed = datetime(2026, 8, 10, tzinfo=timezone.utc)
    samples = []
    for index in range(20):
        samples.append(
            {
                "publishing_job_id": f"job-{index}",
                "platform": "linkedin" if index < 5 else "x",
                "content_type": "post",
                "predicted_roi": 1.0,
                "actual_roi": 1.2,
                "last_metrics_at": (observed + timedelta(minutes=index)).isoformat(),
            }
        )
    samples.extend(
        [
            {
                "publishing_job_id": "job-0",
                "platform": "linkedin",
                "content_type": "post",
                "predicted_roi": 1.0,
                "actual_roi": 9.0,
                "last_metrics_at": (observed - timedelta(days=1)).isoformat(),
            },
            {
                "publishing_job_id": "job-0",
                "platform": "linkedin",
                "content_type": "post",
                "predicted_roi": 1.0,
                "actual_roi": 1.4,
                "last_metrics_at": (observed + timedelta(days=1)).isoformat(),
            },
        ]
    )

    result = StrategyLearningService.compute_platform_calibration(
        workspace_id=workspace_id,
        offer_id=offer_id,
        samples=samples,
        learning_rate_gamma=0.5,
    )

    assert result["sample_count"] == 20
    assert result["learning_active"] is True
    assert result["platform_content_sample_counts"] == {"linkedin:post": 5, "x:post": 15}
    assert result["platform_multipliers"]["linkedin"] != 1.0


def test_report_separates_direct_roi_and_labeled_conversion_estimate():
    published_at = datetime(2026, 8, 10, tzinfo=timezone.utc)
    prediction_snapshot_id = uuid.uuid4()
    job = type(
        "Job",
        (),
        {
            "id": uuid.uuid4(),
            "creation_id": uuid.uuid4(),
            "source_platform_id": "linkedin",
            "remote_refs": {
                "actual_metrics": {
                    "published_at": published_at.isoformat(),
                    "platform_key": "linkedin",
                    "prediction_snapshot_id": str(prediction_snapshot_id),
                    "actual_spend_cny": 100,
                    "direct_attributed_net_revenue_cny": 160,
                    "revenue_attribution": "direct_attribution",
                    "currency": "CNY",
                    "timezone": "Asia/Shanghai",
                    "exchange_rate_to_cny": 1,
                    "conversions": 2,
                    "content_performance": {
                        "content_engagement_rate": 0.12,
                        "engagement_rate_context": {
                            "semantic_label_zh": "LinkedIn 帖子互动率",
                            "unavailable_reason": None,
                            "raw_platform_fields": {"impressions": 100},
                        },
                    },
                }
            },
        },
    )()
    creation = type(
        "Creation",
        (),
        {"id": job.creation_id, "title": "报告", "structured_content": {}, "offer_id": uuid.uuid4()},
    )()
    offer = type("Offer", (), {"conv_value_cny": 50})()
    binding = type("Binding", (), {"platform": "linkedin"})()
    prediction = type(
        "Prediction",
        (),
        {"id": prediction_snapshot_id, "prediction": {"roi_p50": 0.5}},
    )()

    item = ReportService(None)._build_item(
        job,
        creation,
        offer,
        published_at.date(),
        published_at.date(),
        platform=None,
        binding=binding,
        prediction_snapshot=prediction,
    )
    assert item is not None
    assert item.direct_attribution_roi == 0.6
    assert item.conversion_estimate_revenue_cny == 100
    assert item.conversion_estimate_roi == 0.0
    assert item.revenue_attribution == "direct_attribution"
    assert item.engagement_rate == 0.12
    assert item.engagement_metric_label_zh == "内容互动率"
    assert item.engagement_rate_semantic_zh == "LinkedIn 帖子互动率"
    assert item.unavailable_reason is None
    assert not hasattr(item, "content_performance")


def test_cleanup_migration_is_recursive_and_irreversible():
    migration = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "metric1_cleanup_ambiguous_aggregate_metrics.py"
    ).read_text(encoding="utf-8")
    assert "jsonb_each" in migration
    assert "jsonb_array_elements" in migration
    assert "fabricate data" in migration
    assert "def downgrade()" in migration and "pass" in migration
