from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi import HTTPException
from pydantic import ValidationError

from app.application import prediction_service
from app.config import settings
from app.exceptions import ConflictError, register_exception_handlers
from app.application.prediction_service import (
    PREDICTION_INTERNAL_PERSONA,
    PredictionRouteError,
    build_prediction_payload,
    evaluate_shadow_backtest_gate,
    normalize_prediction_result,
    predict_creation,
)
from app.application.setting_service import validate_prediction_profile
from app.application.publishing_service import PublishingService
from app.application.report_service import ReportService
from app.application.strategy_simulation_service import (
    DEFAULT_PLATFORM_MULTIPLIER,
    StrategyLearningService,
    StrategySimulationReviewService,
    compute_actual_roi_from_metrics,
    _predicted_roi_for_platform,
    _store_oransim_prediction,
)
from app.schemas.offer import OfferCreate, OfferResponse, OfferUpdate
from app.schemas.publish import PublishJobMetricsUpdate
from app.schemas.creation import CreationResponse


def _lightgbm_response() -> dict:
    return {
        "model": "lightgbm_quantile",
        "model_version": "0.2.0-alpha",
        "kpi_quantiles": {
            "impressions": {"0.35": 800, "0.5": 1000, "0.65": 1200},
            "clicks": {"0.35": 80, "0.5": 100, "0.65": 120},
            "conversions": {"0.35": 8, "0.5": 10, "0.65": 12},
            "revenue": {"0.35": 900, "0.5": 1200, "0.65": 1500},
        },
    }


def test_prediction_result_preserves_oransim_revenue_cost_and_per_platform():
    normalized = normalize_prediction_result(
        {
            "kpis": {
                "roi": 5.14,
                "roi_std": 0.2,
                "ctr": 0.03,
                "ctr_std": 0.01,
                "cvr": 0.12,
                "cvr_std": 0.02,
                "revenue": 307081,
                "cost": 50000,
                "impressions": 1273810,
                "clicks": 38214,
                "conversions": 6824,
            },
            "per_platform": {
                "douyin": {"revenue": 267821, "cost": 30000, "roi": 7.93},
                "xhs": {"revenue": 88215, "cost": 20000, "roi": 3.41},
            },
            "schema_outputs": {"report_strategy_case": {"title": "case"}},
            "predicted_sentiment": {"positive": 0.7},
            "scenario_summary": {"platform_alloc": {"douyin": 0.6, "xhs": 0.4}},
        }
    )

    assert normalized["roi_p50"] == 5.14
    assert normalized["revenue"] == 307081
    assert normalized["cost"] == 50000
    assert normalized["per_platform"]["douyin"]["roi"] == 7.93
    assert normalized["schema_outputs"]["report_strategy_case"]["title"] == "case"


def test_prediction_payload_uses_offer_budget_and_keeps_conv_value_for_forward_compatibility():
    creation = SimpleNamespace(
        title="Title",
        content="Caption",
        structured_content={"platform_id": "douyin"},
        workspace_id=uuid4(),
    )
    offer = SimpleNamespace(
        platform_budget_json={"douyin": 30000, "xhs": 20000},
        conv_value_cny=99.5,
    )

    payload = build_prediction_payload(None, creation, offer=offer)

    assert payload["total_budget"] == 50000.0
    assert payload["platform_alloc"] == {"douyin": 0.6, "xhs": 0.4}
    assert payload["conv_value_cny"] == 99.5


def test_offer_public_schema_exposes_roi_configuration_fields():
    workspace_id = uuid4()
    payload = {
        "workspace_id": workspace_id,
        "name": "ROI Offer",
        "conv_value_cny": 88.5,
        "platform_budget_json": {"douyin": 30000, "xiaohongshu": 20000},
        "learning_rate_gamma": 0.4,
        "platform_target_roi_json": {"douyin": 1.8},
    }

    created = OfferCreate(**payload)
    updated = OfferUpdate(
        conv_value_cny=99,
        platform_budget_json={"xhs": 12000},
        learning_rate_gamma=0.7,
        platform_target_roi_json={"xhs": 2.0},
    )
    response = OfferResponse(
        id=uuid4(),
        workspace_id=workspace_id,
        name="ROI Offer",
        offer_type="product",
        locale="zh-CN",
        status="active",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        conv_value_cny=created.conv_value_cny,
        platform_budget_json=created.platform_budget_json,
        learning_rate_gamma=created.learning_rate_gamma,
        platform_target_roi_json=created.platform_target_roi_json,
    )

    assert created.conv_value_cny == 88.5
    assert created.platform_budget_json == {"douyin": 30000, "xiaohongshu": 20000}
    assert updated.learning_rate_gamma == 0.7
    assert response.model_dump()["platform_target_roi_json"] == {"douyin": 1.8}


async def test_predict_creation_sends_offer_roi_config_in_oransim_request_body():
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(200, json=_lightgbm_response())

    creation = SimpleNamespace(
        id=uuid4(),
        title="Title",
        content="Caption",
        structured_content={"platform_id": "douyin"},
        workspace_id=uuid4(),
    )
    offer = SimpleNamespace(
        platform_budget_json={"douyin": 30000, "xiaohongshu": 20000},
        conv_value_cny=88,
    )

    result = await predict_creation(
        creation,
        offer=offer,
        base_url="http://oransim-test",
        transport=httpx.MockTransport(handler),
    )

    assert len(captured) == 2
    features = [body["features"] for body in captured]
    assert sorted(item["budget"] for item in features) == [20000.0, 30000.0]
    assert result[prediction_service.PREDICTION_INTERNAL_INPUT]["payload"]["conv_value_cny"] == 88.0
    assert result["profile"] == "lightgbm_fast"


async def test_predict_creation_sends_scene_provider_only_in_internal_oransim_request():
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v2/world_model/predict":
            return httpx.Response(200, json=_lightgbm_response())
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "soul_quotes": [
                    {
                        "persona_id": index,
                        "persona_card": f"card-{index}",
                        "source": "llm",
                        "will_click": True,
                        "purchase_intent_7d": 0.5,
                        "reason": "真实判断",
                    }
                    for index in range(8)
                ],
                "macro": {"llm_calibration": {"global_factor": 1.4}},
            },
        )

    result = await predict_creation(
        SimpleNamespace(
            id=uuid4(),
            title="Title",
            content="Caption",
            structured_content={"platform_id": "xhs"},
            workspace_id=uuid4(),
        ),
        task_params={"prediction_profile": "lightgbm_persona_accuracy"},
        llm_config=SimpleNamespace(
            provider="custom",
            api_key="acceptance-provider-secret",
            base_url="https://provider.example/v1",
            model_name="gpt-scene",
            is_active=True,
            is_approved=True,
        ),
        base_url="http://oransim-test",
        transport=httpx.MockTransport(handler),
    )

    assert captured["payload"]["llm_provider"] == {
        "provider": "openai",
        "api_key": "acceptance-provider-secret",
        "base_url": "https://provider.example/v1",
        "model": "gpt-scene",
    }
    assert "acceptance-provider-secret" not in str(result[prediction_service.PREDICTION_INTERNAL_INPUT])
    assert result["persona_source"] == "llm"
    assert result["persona_calibration"]["xhs"]["bounded_factor"] == 1.2
    assert len(result[PREDICTION_INTERNAL_PERSONA]) == 8
    assert all(item["source"] == "llm" for item in result[PREDICTION_INTERNAL_PERSONA])


async def test_predict_creation_uses_settings_oransim_base_url_when_not_overridden(monkeypatch):
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(200, json=_lightgbm_response())

    monkeypatch.setattr(prediction_service.settings, "ORANSIM_BASE_URL", "http://configured-oransim")

    await predict_creation(
        SimpleNamespace(id=uuid4(), title="Title", content="Caption", structured_content={}, workspace_id=uuid4()),
        transport=httpx.MockTransport(handler),
    )

    assert captured["url"].startswith(
        "http://configured-oransim/api/v2/world_model/predict?model=lightgbm_quantile"
    )


async def test_strategy_review_runtime_passes_offer_to_oransim_and_preserves_raw_score(monkeypatch):
    from app.models.kol_profile import KOLProfile as _KOLProfile  # noqa: F401

    workspace_id = uuid4()
    offer_id = uuid4()
    creation_id = uuid4()
    creation = SimpleNamespace(
        id=creation_id,
        workspace_id=workspace_id,
        offer_id=offer_id,
        title="Title",
        content="Caption",
        structured_content={"platform_id": "xiaohongshu"},
    )
    offer = SimpleNamespace(
        id=offer_id,
        conv_value_cny=88,
        platform_budget_json={"xiaohongshu": 20000, "douyin": 30000},
    )
    captured: dict[str, object] = {}

    class FakeSession:
        def __init__(self):
            self.added = None

        async def get(self, model, entity_id):
            if model.__name__ == "Creation" and entity_id == creation_id:
                return creation
            if model.__name__ == "Offer" and entity_id == offer_id:
                return offer
            return None

        def add(self, obj):
            self.added = obj

        async def flush(self):
            return None

    async def fake_enqueue(_session, *, creation_id, params):
        captured["creation_id"] = creation_id
        captured["task_params"] = params
        return SimpleNamespace(params=params)

    async def no_learning_weight(_service, **_kwargs):
        return None

    monkeypatch.setattr(
        "app.application.strategy_simulation_service._enqueue_strategy_review_task",
        fake_enqueue,
    )
    monkeypatch.setattr(StrategyLearningService, "get_weight", no_learning_weight)

    service = StrategySimulationReviewService(FakeSession())
    review = await service.create_review(
        creation_id=creation_id,
        refresh=True,
    )
    assert review.status == "pending"
    await service.complete_review(
        review=review,
        creation=creation,
        prediction={"roi_p50": 2.2, "per_platform": {"xhs": {"roi": 1.8}}},
    )

    assert captured["creation_id"] == creation.id
    assert captured["task_params"] == {
        "platform": "xhs",
        "strategy_simulation_review_id": str(review.id),
    }
    assert review.status == "completed"
    assert review.raw_score == 1.8
    assert review.adjusted_score == 1.8
    assert review.oransim_request["total_budget"] == 50000.0
    assert review.oransim_request["platform_alloc"] == {"xhs": 0.4, "douyin": 0.6}
    assert creation.structured_content["oransim_prediction"]["roi_p50"] == 2.2


async def test_oransim_task_handler_runtime_passes_creation_offer_to_prediction(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql+asyncpg://content:content@127.0.0.1:55443/content",
    )
    from app.application import task_service
    from app.models.creation import Creation
    from app.models.offer import Offer
    from app.models.workspace import Workspace

    workspace_id = uuid4()
    offer_id = uuid4()
    creation_id = uuid4()
    creation = SimpleNamespace(
        id=creation_id,
        workspace_id=workspace_id,
        offer_id=offer_id,
        structured_content=None,
    )
    offer = SimpleNamespace(
        id=offer_id,
        conv_value_cny=66,
        platform_budget_json={"xiaohongshu": 10000},
    )
    workspace = SimpleNamespace(id=workspace_id, is_test=False)
    captured: dict[str, object] = {}

    class EmptyResult:
        def scalar_one_or_none(self):
            return None

    class FakeSession:
        async def get(self, model, entity_id):
            if model is Creation and entity_id == creation_id:
                return creation
            if model is Offer and entity_id == offer_id:
                return offer
            if model is Workspace and entity_id == workspace_id:
                return workspace
            return None

        async def execute(self, _stmt):
            return EmptyResult()

        async def flush(self):
            return None

    async def fake_predict_creation(
        passed_creation,
        *,
        task_params=None,
        offer=None,
        workspace_is_test=False,
        llm_config=None,
    ):
        captured["creation"] = passed_creation
        captured["task_params"] = task_params
        captured["offer"] = offer
        captured["workspace_is_test"] = workspace_is_test
        captured["llm_config"] = llm_config
        return {"roi_p50": 1.7, "per_platform": {"xhs": {"roi": 1.9}}}

    monkeypatch.setattr(prediction_service, "predict_creation", fake_predict_creation)

    await task_service._handle_oransim_predict(
        FakeSession(),
        SimpleNamespace(entity_id=creation_id, params={"platform": "xiaohongshu"}),
    )

    assert captured["creation"] is creation
    assert captured["offer"] is offer
    assert captured["task_params"]["platform"] == "xiaohongshu"
    assert captured["workspace_is_test"] is False
    assert captured["llm_config"] is None
    assert creation.structured_content["oransim_prediction"]["roi_p50"] == 1.7


async def test_persona_task_uses_scene_provider_without_persisting_secret(monkeypatch):
    from app.application import task_service
    from app.application import setting_service
    from app.models.creation import Creation
    from app.models.llm_config import LLMConfig
    from app.models.offer import Offer
    from app.models.workspace import Workspace
    from app.schemas.prediction import PredictionProfile

    workspace_id = uuid4()
    offer_id = uuid4()
    creation_id = uuid4()
    config_id = uuid4()
    creation = SimpleNamespace(
        id=creation_id,
        workspace_id=workspace_id,
        offer_id=offer_id,
        structured_content=None,
    )
    offer = SimpleNamespace(id=offer_id, platform_budget_json=None, conv_value_cny=None)
    workspace = SimpleNamespace(id=workspace_id, is_test=False)
    scene = SimpleNamespace(config_id=config_id, model_name="scene-model")
    config = SimpleNamespace(
        id=config_id,
        label="场景凭证",
        provider="custom",
        api_key="acceptance-scene-secret",
        base_url="https://provider.example/v1",
        model_name="scene-model",
        is_active=True,
        is_approved=True,
    )
    task = SimpleNamespace(
        entity_id=creation_id,
        params={"platform": "xiaohongshu", "use_llm": True},
    )
    captured: dict[str, object] = {}

    async def fake_prediction_settings(_db, _workspace_id):
        return SimpleNamespace(
            persona_ai_enabled=True,
            prediction_profile=PredictionProfile.LIGHTGBM_PERSONA_ACCURACY,
            override=None,
        )

    async def fake_scene_provider(_db, _scene_key, _model_type):
        return config

    monkeypatch.setattr(setting_service, "get_workspace_prediction_settings", fake_prediction_settings)
    monkeypatch.setattr(setting_service, "get_llm_config_for_scene", fake_scene_provider)

    class ScalarResult:
        def __init__(self, value):
            self.value = value

        def scalar_one_or_none(self):
            return self.value

    class FakeSession:
        def __init__(self):
            self.execute_count = 0

        async def get(self, model, entity_id):
            if model is Creation and entity_id == creation_id:
                return creation
            if model is Offer and entity_id == offer_id:
                return offer
            if model is Workspace and entity_id == workspace_id:
                return workspace
            # Provider governance now verifies the scene-bound config and
            # Workspace authorization before invoking the adapter. Keep this
            # fake aligned with that contract without weakening the runtime.
            if model is LLMConfig and entity_id == config_id:
                return config
            return None

        async def execute(self, _stmt):
            self.execute_count += 1
            # The resolver is patched to return the fixture's scene config;
            # this query is the real Workspace authorization check.
            return ScalarResult(SimpleNamespace(capability_scope=["text_llm"]))

        def add(self, _value):
            return None

        async def flush(self):
            return None

    async def fake_predict_creation(
        passed_creation,
        *,
        task_params=None,
        offer=None,
        workspace_is_test=False,
        llm_config=None,
    ):
        captured["task_params"] = task_params
        captured["llm_config"] = llm_config
        return {"roi_p50": 1.8}

    monkeypatch.setattr(prediction_service, "predict_creation", fake_predict_creation)

    await task_service._handle_oransim_predict(FakeSession(), task)

    resolved = captured["llm_config"]
    assert resolved.model_name == "scene-model"
    assert resolved.api_key == "acceptance-scene-secret"
    assert captured["task_params"]["prediction_profile"] == "lightgbm_persona_accuracy"
    assert "use_llm" not in captured["task_params"]
    assert task.params == {"platform": "xiaohongshu", "use_llm": True}
    assert "acceptance-scene-secret" not in str(task.params)
    assert "acceptance-scene-secret" not in str(creation.structured_content)


def test_oransim_task_handler_passes_creation_offer_to_prediction():
    source = Path("app/application/task_service.py").read_text(encoding="utf-8")

    assert "from app.models.offer import Offer" in source
    assert "offer = await session.get(Offer, creation.offer_id)" in source
    assert "offer=offer" in source


def test_creation_prediction_status_uses_task_state_and_structured_prediction():
    from app.api.creations import _prediction_status_from

    creation = SimpleNamespace(structured_content={})

    assert _prediction_status_from(creation, None) == ("pending", None)
    creation.source_app = "script_writer"
    assert _prediction_status_from(creation, None) == ("not_started", None)
    for status in ("pending", "running", "completed", "failed"):
        task = SimpleNamespace(status=status, error_message=None)
        assert _prediction_status_from(creation, task) == (status, None)
    creation.source_app = "acceptance_fixture"
    assert _prediction_status_from(creation, SimpleNamespace(status="running", error_message=None)) == ("running", None)
    assert _prediction_status_from(creation, SimpleNamespace(status="failed", error_message="oransim unavailable")) == (
        "failed",
        "oransim unavailable",
    )

    creation.structured_content = {"oransim_prediction": {"status": "done", "roi_p50": 2.2}}
    assert _prediction_status_from(creation, SimpleNamespace(status="pending", error_message=None)) == ("completed", None)

    creation.structured_content = {"oransim_prediction": {"status": "error", "error": "provider temporarily unavailable"}}
    assert _prediction_status_from(creation, SimpleNamespace(status="completed", error_message=None)) == (
        "failed",
        "provider temporarily unavailable",
    )


def test_script_batch_persists_prediction_task_id_for_slow_chain_audit():
    source = Path("app/application/script_service.py").read_text(encoding="utf-8")

    assert "_attach_prediction_task_id" in source
    assert 'structured["prediction_task_id"] = str(task_id)' in source
    assert "await self._attach_prediction_task_id(creation_id=creation_id, task_id=task.id)" in source


def test_metrics_update_requires_cost_and_revenue_or_conversions():
    common = {
        "published_at": datetime.now(timezone.utc),
        "source": "manual",
    }

    with pytest.raises(ValidationError):
        PublishJobMetricsUpdate(**common, revenue=1200)
    with pytest.raises(ValidationError):
        PublishJobMetricsUpdate(**common, cost=500)

    data = PublishJobMetricsUpdate(**common, revenue=1200, cost=500)
    assert data.revenue == 1200
    assert data.cost == 500
    assert data.impressions is None
    assert not hasattr(data, "interactions")

    with pytest.raises(ValidationError):
        PublishJobMetricsUpdate(**common, revenue=1200, cost=500, impressions=1000, interactions=80)


async def test_update_job_metrics_writes_roi_metrics_and_triggers_learning(monkeypatch):
    job = SimpleNamespace(
        id=uuid4(),
        workspace_id=uuid4(),
        creation_id=uuid4(),
        approval_status="confirmed",
        remote_refs=None,
        source_platform_id="xhs",
        payload_snapshot={},
    )
    data = PublishJobMetricsUpdate(
        published_at=datetime(2026, 6, 17, 8, 0, tzinfo=timezone.utc),
        source="manual",
        cost=500,
        revenue=1200,
    )
    refreshed: dict[str, object] = {}

    class FakeSession:
        async def get(self, _model, _id):
            return SimpleNamespace(structured_content={"platform_id": "xhs"})

        async def flush(self):
            return None

    async def fake_refresh_for_job(self, refreshed_job):
        refreshed["job"] = refreshed_job
        return None

    svc = PublishingService(FakeSession())
    svc.get_job = AsyncMock(return_value=job)
    svc._refresh_compat_fields = AsyncMock()
    svc._update_kol_avg_roi = AsyncMock()
    snapshot = SimpleNamespace(id=uuid4(), profile="lightgbm_fast", mode="lightgbm")
    svc._bound_prediction_for_metrics = AsyncMock(return_value=snapshot)
    monkeypatch.setattr(StrategyLearningService, "refresh_for_job", fake_refresh_for_job)

    updated = await svc.update_job_metrics(job.id, data)

    assert updated is job
    actual = job.remote_refs["actual_metrics"]
    assert actual["published_at"] == "2026-06-17T08:00:00+00:00"
    assert actual["source"] == "manual"
    assert actual["cost"] == 500.0
    assert actual["revenue"] == 1200.0
    assert actual["actual_spend_cny"] == 500.0
    assert actual["direct_attributed_net_revenue_cny"] == 1200.0
    assert actual["revenue_attribution"] == "direct_attribution"
    assert actual["prediction_snapshot_id"] == str(snapshot.id)
    assert refreshed["job"] is job


def test_publish_metrics_routes_keep_patch_and_deprecated_put_contract():
    source = Path("app/api/publish.py").read_text(encoding="utf-8")

    assert '@router.put("/jobs/{job_id}/metrics", status_code=410, deprecated=True)' in source
    assert '@publishing_jobs_router.patch("/{job_id}/metrics", response_model=PublishJobResponse)' in source


async def test_deprecated_put_metrics_endpoint_returns_410(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql+asyncpg://content:content@127.0.0.1:55443/content",
    )
    from app.api.publish import update_publish_job_metrics

    data = PublishJobMetricsUpdate(
        published_at=datetime(2026, 6, 17, 8, 0, tzinfo=timezone.utc),
        source="manual",
        cost=500,
        revenue=1200,
    )

    with pytest.raises(HTTPException) as exc:
        await update_publish_job_metrics(uuid4(), data, request=None, db=None)

    assert exc.value.status_code == 410
    assert "Use PATCH /api/v1/publishing-jobs/{id}/metrics" in exc.value.detail


async def test_metrics_routes_patch_confirmed_job_and_put_returns_410_via_asgi(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql+asyncpg://content:content@127.0.0.1:55443/content",
    )
    from app.api import publish as publish_api

    job_id = uuid4()
    workspace_id = uuid4()
    creation_id = uuid4()
    now = datetime.now(timezone.utc)
    job = SimpleNamespace(
        id=job_id,
        workspace_id=workspace_id,
        creation_id=creation_id,
        review_channel_id=uuid4(),
        dispatch_channel_id=None,
        source_platform_id="xhs",
        payload_snapshot={},
        review_status="delivered",
        approval_status="confirmed",
        dispatch_status="not_requested",
        retry_count_review=0,
        retry_count_dispatch=0,
        max_retries=3,
        remote_refs={},
        last_error=None,
        review_delivered_at=now,
        confirmed_at=now,
        dispatch_delivered_at=None,
        feishu_approval_instance_code=None,
        created_at=now,
        updated_at=now,
    )

    class FakePublishingService:
        def __init__(self, _db):
            pass

        async def get_job(self, requested_job_id):
            assert requested_job_id == job_id
            return job

        async def update_job_metrics(self, requested_job_id, data, *, actor_user_id=None):
            assert requested_job_id == job_id
            assert actor_user_id is not None
            if job.approval_status != "confirmed":
                raise ConflictError("Only confirmed jobs can record actual metrics")
            refs = dict(job.remote_refs or {})
            actual_metrics = {
                "published_at": data.published_at.isoformat(),
                "source": data.source,
                "cost": data.cost,
                "revenue": data.revenue,
                "conversions": data.conversions,
            }
            if data.impressions is not None:
                actual_metrics["impressions"] = data.impressions
            refs["actual_metrics"] = actual_metrics
            job.remote_refs = refs
            return job

    async def fake_get_request_user(_db, _request):
        return SimpleNamespace(id=uuid4(), is_admin=True, workspace_id=workspace_id)

    class FakeDB:
        async def commit(self):
            return None

        async def refresh(self, _obj):
            return None

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(publish_api.router, prefix="/api/v1")
    app.include_router(publish_api.publishing_jobs_router, prefix="/api/v1")
    app.dependency_overrides[publish_api.get_db] = lambda: FakeDB()
    monkeypatch.setattr(publish_api, "PublishingService", FakePublishingService)
    monkeypatch.setattr(publish_api, "get_request_user", fake_get_request_user)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        patch_response = await client.patch(
            f"/api/v1/publishing-jobs/{job_id}/metrics",
            json={
                "published_at": "2026-06-17T08:00:00Z",
                "source": "manual",
                "cost": 500,
                "revenue": 1200,
            },
        )
        assert patch_response.status_code == 200
        assert patch_response.json()["remote_refs"]["actual_metrics"]["cost"] == 500.0

        job.approval_status = "pending"
        conflict_response = await client.patch(
            f"/api/v1/publishing-jobs/{job_id}/metrics",
            json={
                "published_at": "2026-06-17T08:00:00Z",
                "source": "manual",
                "cost": 500,
                "revenue": 1200,
            },
        )
        assert conflict_response.status_code == 409

        put_response = await client.put(
            f"/api/v1/publish/jobs/{job_id}/metrics",
            json={
                "published_at": "2026-06-17T08:00:00Z",
                "source": "manual",
                "cost": 500,
                "revenue": 1200,
            },
        )
        assert put_response.status_code == 410


async def test_strategy_simulation_learning_and_ranked_routes_via_asgi(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql+asyncpg://content:content@127.0.0.1:55443/content",
    )
    from app.api import strategy_simulations as strategy_api

    workspace_id = uuid4()
    offer_id = uuid4()
    creation_id = uuid4()

    async def fake_ensure_offer_access(_db, _request, requested_offer_id):
        assert requested_offer_id == offer_id
        return SimpleNamespace(id=offer_id, workspace_id=workspace_id)

    class FakeStrategyLearningService:
        def __init__(self, _db):
            pass

        async def learning_status(self, *, workspace_id: uuid4, offer_id: uuid4, platform: str):
            return {
                "workspace_id": workspace_id,
                "offer_id": offer_id,
                "platform": "xhs",
                "sample_count": 20,
                "threshold": 20,
                "learning_active": True,
                "platform_multipliers": {"xhs": 1.2},
                "platform_roi_deltas": {"xhs": 0.4},
                "platform_sample_counts": {"xhs": 20},
                "platform_sample_count": 20,
                "platform_learning_active": True,
                "platform_multiplier": 1.2,
                "last_metrics_at": None,
                "computed_at": None,
            }

        async def ranked_creations(self, *, workspace_id: uuid4, offer_id: uuid4, platform: str):
            return [
                {
                    "creation_id": creation_id,
                    "workspace_id": workspace_id,
                    "offer_id": offer_id,
                    "title": "Ranked creation",
                    "platform": "xhs",
                    "raw_score": 2.0,
                    "adjusted_score": 2.4,
                    "platform_multiplier": 1.2,
                    "platform_sample_count": 20,
                    "platform_learning_active": True,
                    "rank_reason": "ROI 学习校准 1.2 已生效，平台有效样本 20 条",
                }
            ]

    class FakeDB:
        pass

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(strategy_api.router, prefix="/api/v1")
    app.dependency_overrides[strategy_api.get_db] = lambda: FakeDB()
    monkeypatch.setattr(strategy_api, "ensure_offer_access", fake_ensure_offer_access)
    monkeypatch.setattr(strategy_api, "StrategyLearningService", FakeStrategyLearningService)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        status_response = await client.get(
            f"/api/v1/strategy-simulations/learning-status?offer_id={offer_id}&platform=xiaohongshu"
        )
        ranked_response = await client.get(
            f"/api/v1/strategy-simulations/ranked-creations?offer_id={offer_id}&platform=xiaohongshu"
        )

    assert status_response.status_code == 200
    status = status_response.json()
    assert status["platform"] == "xhs"
    assert status["platform_sample_count"] == 20
    assert status["platform_learning_active"] is True
    assert status["platform_multiplier"] == 1.2

    assert ranked_response.status_code == 200
    ranked = ranked_response.json()
    assert ranked[0]["raw_score"] == 2.0
    assert ranked[0]["adjusted_score"] == 2.4
    assert ranked[0]["platform_sample_count"] == 20
    assert ranked[0]["platform_learning_active"] is True


def test_openapi_marks_deprecated_put_metrics_as_gone_only():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    put_operation = schema["paths"]["/api/v1/publish/jobs/{job_id}/metrics"]["put"]
    patch_operation = schema["paths"]["/api/v1/publishing-jobs/{job_id}/metrics"]["patch"]

    assert "410" in put_operation["responses"]
    assert "200" not in put_operation["responses"]
    assert "200" in patch_operation["responses"]


def test_openapi_publish_metrics_schema_matches_manual_snapshot_and_legacy_roi_contract():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    metrics_schema = json.loads(schema_path.read_text(encoding="utf-8"))["components"]["schemas"][
        "PublishJobMetricsUpdate"
    ]

    assert metrics_schema["required"] == ["source"]
    assert "total_commission" not in metrics_schema["properties"]
    assert "impressions" in metrics_schema["properties"]
    assert "interactions" not in metrics_schema["properties"]
    assert "platform_key" in metrics_schema["properties"]
    assert "content_type_key" in metrics_schema["properties"]
    assert "snapshot_at" in metrics_schema["properties"]
    assert "content_performance" in metrics_schema["properties"]
    assert "unavailable_fields" in metrics_schema["properties"]
    assert "anyOf" in metrics_schema["properties"]["cost"]
    assert "anyOf" in metrics_schema["properties"]["revenue"]
    assert "anyOf" in metrics_schema["properties"]["conversions"]


def test_compute_actual_roi_uses_direct_revenue_only():
    direct_metrics = {
        "actual_spend_cny": 500,
        "direct_attributed_net_revenue_cny": 1200,
        "revenue_attribution": "direct_attribution",
        "currency": "CNY",
        "timezone": "Asia/Shanghai",
        "exchange_rate_to_cny": 1,
    }
    assert compute_actual_roi_from_metrics(direct_metrics, conv_value_cny=None) == 1.4
    with pytest.raises(ValueError, match="Direct-attributed"):
        compute_actual_roi_from_metrics(
            {
                "actual_spend_cny": 300,
                "conversions": 12,
                "revenue_attribution": "conversion_estimate",
                "currency": "CNY",
                "timezone": "Asia/Shanghai",
                "exchange_rate_to_cny": 1,
            },
            conv_value_cny=50,
        )

    with pytest.raises(ValueError):
        compute_actual_roi_from_metrics({"conversions": 12, "cost": 300}, conv_value_cny=None)
    with pytest.raises(ValueError):
        compute_actual_roi_from_metrics({**direct_metrics, "actual_spend_cny": 0}, conv_value_cny=None)
    with pytest.raises(ValueError):
        compute_actual_roi_from_metrics(
            {"content_performance": {"views": 10000, "clicks": 500, "likes": 80, "saves": 20}},
            conv_value_cny=None,
        )


async def test_update_kol_avg_roi_uses_actual_roi_not_interaction_rate():
    workspace_id = uuid4()
    kol_profile_id = uuid4()
    relation = SimpleNamespace(
        workspace_id=workspace_id,
        kol_profile_id=kol_profile_id,
        average_roi_p50=None,
    )
    rows = [
        (
            SimpleNamespace(
                workspace_id=workspace_id,
                approval_status="confirmed",
                payload_snapshot={"selected_kol": {"kol_profile_id": str(kol_profile_id)}},
                remote_refs={"actual_metrics": {
                    "actual_spend_cny": 500,
                    "direct_attributed_net_revenue_cny": 1200,
                    "revenue_attribution": "direct_attribution",
                    "currency": "CNY",
                    "timezone": "Asia/Shanghai",
                    "exchange_rate_to_cny": 1,
                }},
            ),
            SimpleNamespace(offer_id=uuid4()),
            SimpleNamespace(conv_value_cny=None),
        ),
        (
            SimpleNamespace(
                workspace_id=workspace_id,
                approval_status="confirmed",
                payload_snapshot={"selected_kol": {"kol_profile_id": str(kol_profile_id)}},
                remote_refs={"actual_metrics": {
                    "actual_spend_cny": 300,
                    "direct_attributed_net_revenue_cny": 600,
                    "revenue_attribution": "direct_attribution",
                    "currency": "CNY",
                    "timezone": "Asia/Shanghai",
                    "exchange_rate_to_cny": 1,
                }},
            ),
            SimpleNamespace(offer_id=uuid4()),
            SimpleNamespace(conv_value_cny=None),
        ),
        (
            SimpleNamespace(
                workspace_id=workspace_id,
                approval_status="confirmed",
                payload_snapshot={"selected_kol": {"kol_profile_id": str(kol_profile_id)}},
                remote_refs={"actual_metrics": {
                    "actual_spend_cny": 200,
                    "conversions": 3,
                    "revenue_attribution": "conversion_estimate",
                    "currency": "CNY",
                    "timezone": "Asia/Shanghai",
                    "exchange_rate_to_cny": 1,
                }},
            ),
            SimpleNamespace(offer_id=uuid4()),
            None,
        ),
    ]

    class FakeResult:
        def __init__(self, value):
            self.value = value

        def scalar_one_or_none(self):
            return self.value

        def scalars(self):
            return self

        def all(self):
            return self.value

    class FakeSession:
        def __init__(self):
            self.calls = 0

        async def execute(self, _stmt):
            self.calls += 1
            if self.calls == 1:
                return FakeResult(relation)
            return FakeResult(rows)

        async def flush(self):
            return None

    svc = PublishingService(FakeSession())
    await svc._update_kol_avg_roi(
        SimpleNamespace(
            workspace_id=workspace_id,
            payload_snapshot={"selected_kol": {"kol_profile_id": str(kol_profile_id)}},
        )
    )

    assert relation.average_roi_p50 == 1.2


def test_learning_weight_aggregates_platform_roi_into_offer_single_json_record():
    workspace_id = uuid4()
    offer_id = uuid4()
    samples = [
        {"platform": "douyin", "predicted_roi": 2.0, "actual_roi": 3.0, "last_metrics_at": "2026-06-01T00:00:00+00:00"}
        for _ in range(20)
    ]
    result = StrategyLearningService.compute_platform_calibration(
        workspace_id=workspace_id,
        offer_id=offer_id,
        samples=samples,
        learning_rate_gamma=0.5,
    )

    assert result["sample_count"] == 20
    assert result["platform_sample_counts"] == {"douyin": 20}
    assert result["platform_roi_deltas"] == {"douyin": 0.5}
    assert result["platform_multipliers"] == {"douyin": 1.25}
    assert result["learning_active"] is True


def test_learning_weight_uses_default_multiplier_for_cold_start():
    result = StrategyLearningService.compute_platform_calibration(
        workspace_id=uuid4(),
        offer_id=uuid4(),
        samples=[{"platform": "xhs", "predicted_roi": 2.0, "actual_roi": 3.0} for _ in range(19)],
        learning_rate_gamma=0.5,
    )

    assert result["sample_count"] == 19
    assert result["platform_sample_counts"] == {"xhs": 19}
    assert result["platform_multipliers"] == {"xhs": DEFAULT_PLATFORM_MULTIPLIER}
    assert result["learning_active"] is False


async def test_learning_status_returns_platform_specific_fields():
    workspace_id = uuid4()
    offer_id = uuid4()
    svc = StrategyLearningService(None)
    svc.get_weight = AsyncMock(
        return_value=SimpleNamespace(
            workspace_id=workspace_id,
            offer_id=offer_id,
            sample_count=24,
            threshold=20,
            learning_active=True,
            platform_multipliers={"xhs": 1.2, "douyin": 0.9},
            platform_roi_deltas={"xhs": 0.4},
            platform_sample_counts={"xhs": 7, "douyin": 17},
            last_metrics_at=datetime(2026, 6, 17, 8, 0, tzinfo=timezone.utc),
            computed_at=datetime(2026, 6, 17, 9, 0, tzinfo=timezone.utc),
        )
    )

    status = await svc.learning_status(workspace_id=workspace_id, offer_id=offer_id, platform="xiaohongshu")

    assert status["platform"] == "xhs"
    assert status["platform_sample_count"] == 7
    assert status["platform_multiplier"] == 1.2
    assert status["platform_learning_active"] is True


async def test_ranked_creations_returns_platform_specific_learning_fields(monkeypatch):
    workspace_id = uuid4()
    offer_id = uuid4()
    creation = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        offer_id=offer_id,
        title="XHS Creation",
        structured_content={
            "platform_id": "xiaohongshu",
            "oransim_prediction": {"roi_p50": 2.0, "per_platform": {"xhs": {"roi": 2.5}}},
        },
        created_at=datetime(2026, 6, 17, 9, 0, tzinfo=timezone.utc),
    )

    class FakeResult:
        def scalars(self):
            return self

        def all(self):
            return [creation]

    class FakeSession:
        async def execute(self, _stmt):
            return FakeResult()

    svc = StrategyLearningService(FakeSession())
    svc.get_weight = AsyncMock(
        return_value=SimpleNamespace(
            learning_active=True,
            platform_multipliers={"xhs": 1.2},
            platform_sample_counts={"xhs": 21},
        )
    )
    monkeypatch.setattr(
        "app.application.strategy_simulation_service._selected_prediction_snapshot",
        AsyncMock(return_value=SimpleNamespace(prediction=creation.structured_content["oransim_prediction"])),
    )

    ranked = await svc.ranked_creations(workspace_id=workspace_id, offer_id=offer_id, platform="xiaohongshu")

    assert ranked[0]["raw_score"] == 2.5
    assert ranked[0]["adjusted_score"] == 3.0
    assert ranked[0]["platform_sample_count"] == 21
    assert ranked[0]["platform_learning_active"] is True
    assert "21" in ranked[0]["rank_reason"]


def test_report_item_compares_predicted_roi_with_actual_roi_not_interaction_rate():
    workspace_id = uuid4()
    offer_id = uuid4()
    published_at = datetime(2026, 6, 17, 8, 0, tzinfo=timezone.utc)
    job = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        creation_id=uuid4(),
        source_platform_id="xhs",
        remote_refs={
            "actual_metrics": {
                "published_at": published_at.isoformat(),
                "source": "manual",
                "actual_spend_cny": 500,
                "direct_attributed_net_revenue_cny": 1200,
                "revenue_attribution": "direct_attribution",
                "currency": "CNY",
                "timezone": "Asia/Shanghai",
                "exchange_rate_to_cny": 1,
            }
        },
    )
    prediction_snapshot_id = uuid4()
    job.remote_refs["actual_metrics"]["prediction_snapshot_id"] = str(prediction_snapshot_id)
    creation = SimpleNamespace(
        id=job.creation_id,
        workspace_id=workspace_id,
        offer_id=offer_id,
        title="ROI Report Creation",
        structured_content={"oransim_prediction": {"roi_p50": 1.0, "roi_p35": 0.8, "roi_p65": 1.2}},
    )
    offer = SimpleNamespace(id=offer_id, conv_value_cny=None)
    binding = SimpleNamespace(platform="xhs")
    prediction_snapshot = SimpleNamespace(
        id=prediction_snapshot_id,
        prediction={"roi_p50": 1.0, "roi_p35": 0.8, "roi_p65": 1.2},
    )

    item = ReportService(None)._build_item(
        job,
        creation,
        offer,
        published_at.date(),
        published_at.date(),
        platform=None,
        binding=binding,
        prediction_snapshot=prediction_snapshot,
    )

    assert item is not None
    assert item.direct_attribution_roi == 1.4
    assert item.direct_attributed_net_revenue_cny == 1200
    assert item.engagement_rate is None
    assert item.unavailable_reason == "平台目录尚无适用的互动率规则"
    assert item.deviation_ratio == 0.4
    assert item.deviation_direction == "underestimated"


def test_report_item_keeps_zero_cost_performance_visible_without_roi():
    published_at = datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc)
    job = SimpleNamespace(
        id=uuid4(),
        workspace_id=uuid4(),
        creation_id=uuid4(),
        source_platform_id="xiaohongshu",
        remote_refs={
            "actual_metrics": {
                "published_at": published_at.isoformat(),
                "platform_key": "xiaohongshu",
                "source": "manual",
                "cost": 0,
                "revenue": None,
                "conversions": None,
                "content_performance": {
                    "likes": 12,
                    "comments": 3,
                    "collects": 4,
                    "snapshot_at": published_at.isoformat(),
                    "source": "manual",
                    "recorded_at": published_at.isoformat(),
                },
            }
        },
    )
    creation = SimpleNamespace(
        id=job.creation_id,
        workspace_id=job.workspace_id,
        offer_id=None,
        title="Organic performance",
        structured_content={"oransim_prediction": {"roi_p50": 1.0}},
    )

    item = ReportService(None)._build_item(
        job,
        creation,
        None,
        published_at.date(),
        published_at.date(),
        platform=None,
    )

    assert item is not None
    assert item.direct_attribution_roi is None
    assert item.roi_eligible is False
    assert item.deviation_pct is None
    assert item.deviation_direction == "not_applicable"
    assert item.unavailable_reason == "平台目录尚无适用的互动率规则"


async def test_learning_status_explains_offer_level_and_platform_level_activation():
    workspace_id = uuid4()
    offer_id = uuid4()
    weight = SimpleNamespace(
        workspace_id=workspace_id,
        offer_id=offer_id,
        sample_count=20,
        learning_active=True,
        platform_multipliers={"douyin": 1.25},
        platform_roi_deltas={"douyin": 0.5},
        platform_sample_counts={"douyin": 20},
        last_metrics_at=None,
        computed_at=None,
    )
    svc = StrategyLearningService(SimpleNamespace())
    svc.get_weight = AsyncMock(return_value=weight)

    missing_platform = await svc.learning_status(workspace_id=workspace_id, offer_id=offer_id, platform="xhs")
    active_platform = await svc.learning_status(workspace_id=workspace_id, offer_id=offer_id, platform="douyin")

    assert missing_platform["learning_active"] is True
    assert missing_platform["platform_sample_count"] == 0
    assert missing_platform["platform_learning_active"] is False
    assert missing_platform["platform_multiplier"] == DEFAULT_PLATFORM_MULTIPLIER
    assert active_platform["platform_sample_count"] == 20
    assert active_platform["platform_learning_active"] is True
    assert active_platform["platform_multiplier"] == 1.25


async def test_ranked_creations_keeps_raw_score_when_learning_active_but_platform_has_no_samples(monkeypatch):
    workspace_id = uuid4()
    offer_id = uuid4()
    creation = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        offer_id=offer_id,
        title="XHS creation",
        created_at=datetime.now(timezone.utc),
        structured_content={
            "platform_id": "xiaohongshu",
            "oransim_prediction": {
                "roi_p50": 2.0,
                "per_platform": {"xhs": {"roi": 2.0}},
            },
        },
    )
    weight = SimpleNamespace(
        learning_active=True,
        platform_multipliers={"douyin": 1.25},
        platform_sample_counts={"douyin": 20},
    )

    class FakeResult:
        def scalars(self):
            return self

        def all(self):
            return [creation]

    class FakeSession:
        async def execute(self, _stmt):
            return FakeResult()

    svc = StrategyLearningService(FakeSession())
    svc.get_weight = AsyncMock(return_value=weight)
    monkeypatch.setattr(
        "app.application.strategy_simulation_service._selected_prediction_snapshot",
        AsyncMock(return_value=SimpleNamespace(prediction=creation.structured_content["oransim_prediction"])),
    )

    ranked = await svc.ranked_creations(workspace_id=workspace_id, offer_id=offer_id, platform="xhs")

    assert ranked[0]["raw_score"] == 2.0
    assert ranked[0]["adjusted_score"] == 2.0
    assert ranked[0]["platform_multiplier"] == DEFAULT_PLATFORM_MULTIPLIER
    assert "Oransim" in ranked[0]["rank_reason"]


def test_review_prediction_storage_feeds_learning_roi_lookup_with_platform_aliases():
    creation = SimpleNamespace(structured_content=None)
    prediction = {
        "roi_p50": 2.2,
        "per_platform": {
            "xiaohongshu": {"roi": 1.8},
        },
    }

    _store_oransim_prediction(creation, prediction)

    assert creation.structured_content["oransim_prediction"] == prediction
    assert _predicted_roi_for_platform(creation, "xhs") == 1.8
    assert _predicted_roi_for_platform(creation, "douyin") == 2.2


def test_prediction_profile_contract_rejects_sidecar_legacy_and_unknown_values():
    assert validate_prediction_profile("lightgbm_fast") == "lightgbm_fast"
    assert validate_prediction_profile("lightgbm_persona_accuracy") == "lightgbm_persona_accuracy"
    for value in ("lightgbm_sidecar", "oransim_legacy_hawkes", "unknown"):
        with pytest.raises(HTTPException) as raised:
            validate_prediction_profile(value)
        assert raised.value.status_code == 422
        assert raised.value.detail == {
            "code": "CONTENT_PREDICTION_PROFILE_UNSUPPORTED",
            "message": "Unsupported prediction profile",
            "value": value,
            "allowed": ["lightgbm_fast", "lightgbm_persona_accuracy"],
        }


async def test_persona_route_rejects_mock_fallback_without_numeric_success():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v2/world_model/predict":
            return httpx.Response(200, json=_lightgbm_response())
        return httpx.Response(
            200,
            json={
                "soul_quotes": [
                    {
                        "persona_id": index,
                        "persona_card": f"card-{index}",
                        "source": "mock-fallback",
                        "will_click": True,
                        "purchase_intent_7d": 0.5,
                        "reason": "fallback",
                    }
                    for index in range(8)
                ],
                "macro": {"llm_calibration": {"global_factor": 1.0}},
            },
        )

    with pytest.raises(PredictionRouteError) as raised:
        await predict_creation(
            SimpleNamespace(
                id=uuid4(),
                title="Title",
                content="Caption",
                structured_content={"platform_id": "xhs"},
                workspace_id=uuid4(),
            ),
            task_params={"prediction_profile": "lightgbm_persona_accuracy"},
            llm_config=SimpleNamespace(
                provider="openai",
                api_key="real-provider-secret",
                base_url="https://provider.example/v1",
                model_name="real-model",
                is_active=True,
                is_approved=True,
            ),
            base_url="http://oransim-test",
            transport=httpx.MockTransport(handler),
        )

    assert raised.value.failure_source == "persona_source_unsupported"
    assert not hasattr(raised.value, "prediction")


def test_real_data_gate_requires_10000_items_or_30_consecutive_calendar_days():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    real = {
        "source": "manual",
        "status": "completed",
        "prediction_snapshot_id": str(uuid4()),
        "actual": 1,
        "observed_at": start,
    }
    synthetic = {**real, "source": "synthetic"}

    assert evaluate_shadow_backtest_gate([synthetic] * 10_000).qualified_items == 0
    assert evaluate_shadow_backtest_gate([real] * 9_999).passed is False
    assert evaluate_shadow_backtest_gate([real] * 10_000).passed is True

    gapped = [real, {**real, "observed_at": start + timedelta(days=30)}]
    assert evaluate_shadow_backtest_gate(gapped).observation_days == 1
    assert evaluate_shadow_backtest_gate(gapped).passed is False

    consecutive = [{**real, "observed_at": start + timedelta(days=day)} for day in range(30)]
    gate = evaluate_shadow_backtest_gate(consecutive)
    assert gate.observation_days == 30
    assert gate.passed is True


def test_prediction_openapi_contract_exposes_traceability_and_only_approved_profiles():
    runtime = CreationResponse.model_json_schema()
    prediction = runtime["properties"]["oransim_prediction"]
    projection_ref = prediction["anyOf"][0]["$ref"]
    projection = runtime["$defs"][projection_ref.rsplit("/", 1)[-1]]
    profile_ref = projection["properties"]["profile"]["anyOf"][0]["$ref"]

    assert runtime["$defs"][profile_ref.rsplit("/", 1)[-1]]["enum"] == [
        "lightgbm_fast",
        "lightgbm_persona_accuracy",
    ]
    for field in (
        "prediction_snapshot_id",
        "model_version",
        "feature_version",
        "persona_source",
        "persona_failure_reason",
    ):
        assert field in projection["properties"]

    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    checked_in = json.loads(schema_path.read_text(encoding="utf-8"))
    assert checked_in["components"]["schemas"]["PredictionProfile"]["enum"] == [
        "lightgbm_fast",
        "lightgbm_persona_accuracy",
    ]
    checked_projection = checked_in["components"]["schemas"]["PredictionResultProjection"]
    assert "prediction_snapshot_id" in checked_projection["properties"]
