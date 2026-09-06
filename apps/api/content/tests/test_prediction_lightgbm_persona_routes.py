from __future__ import annotations

import os
from types import SimpleNamespace
from uuid import uuid4

# Keep API module collection independent from a shell-provided synchronous
# DATABASE_URL; no live database is needed for these route tests.
if not os.environ.get("DATABASE_URL", "").startswith(("postgresql+asyncpg://", "sqlite+aiosqlite://")):
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

import httpx
import pytest

from app.application.prediction_service import (
    PREDICTION_INTERNAL_INPUT,
    PREDICTION_INTERNAL_PERSONA,
    PredictionRouteError,
    LIGHTGBM_FEATURE_VERSION,
    LIGHTGBM_MODEL_VERSION,
    persist_prediction_result,
    predict_creation,
    _build_llm_provider_override,
    freeze_publishing_prediction_snapshot,
)


def _lightgbm_body() -> dict:
    return {
        "model": "lightgbm_quantile",
        "model_version": LIGHTGBM_MODEL_VERSION,
        "kpi_quantiles": {
            key: {"0.35": 1.0, "0.5": 2.0, "0.65": 3.0}
            for key in ("impressions", "clicks", "conversions", "revenue")
        },
    }


def _creation() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        workspace_id=uuid4(),
        title="标题",
        content="正文",
        structured_content={"platform_id": "xhs"},
    )


def _persona_body(*, source: str = "llm", souls: int = 8) -> dict:
    return {
        "soul_quotes": [
            {
                "persona_id": index,
                "persona_card": f"card-{index}",
                "source": source,
                "will_click": True,
                "purchase_intent_7d": 0.5,
                "reason": "真实判断",
                "_latency_ms": 25 + index,
                "_tokens_in": 100 + index,
                "_tokens_out": 20 + index,
                "_raw_preview": "must-never-persist",
                **(
                    {
                        "_batch_cost_cny": 0.0123,
                        "_batch_tokens": {"in": 828, "out": 188},
                    }
                    if index == 0
                    else {}
                ),
            }
            for index in range(souls)
        ],
        "macro": {"llm_calibration": {"global_factor": 1.0}},
    }


def _provider() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        provider="deepseek",
        api_key="runtime-only-secret",
        base_url="https://api.deepseek.com/v1",
        model_name="deepseek-v4-flash",
        is_active=True,
        is_approved=True,
        source="workspace_override",
    )


def _persona_body_with_parse_error(*, top_level: bool = False) -> dict:
    body = _persona_body()
    if top_level:
        body["parse_error_count"] = 1
    else:
        body["soul_quotes"][0]["parse_error_count"] = 1
    return body


def _persona_body_with_parse_errors_list(*, top_level: bool = False) -> dict:
    body = _persona_body()
    if top_level:
        body["parse_errors"] = ["soul-1"]
    else:
        body["soul_quotes"][0]["parse_errors"] = ["invalid json"]
    return body


@pytest.mark.parametrize(
    "alias",
    [
        "deepseek",
        "openai_compat",
        "openai-compatible",
        "OpenAI Compatible",
        "deepseek-compatible",
        "deepseek/compatible",
    ],
)
def test_provider_aliases_normalize_to_oransim_openai_compatibility(alias: str):
    provider = _provider()
    provider.provider = alias
    assert _build_llm_provider_override(provider)["provider"] == "openai"


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"is_active": False, "is_approved": True}, "persona_provider_inactive"),
        ({"is_active": True, "is_approved": False}, "persona_provider_unapproved"),
        ({}, "persona_provider_inactive"),
    ],
)
def test_provider_requires_explicit_active_and_approved_policy(fields: dict, message: str):
    provider = SimpleNamespace(
        provider="deepseek",
        api_key="runtime-only-secret",
        base_url="https://api.deepseek.com/v1",
        model_name="deepseek-v4-flash",
        **fields,
    )
    with pytest.raises(ValueError, match=message):
        _build_llm_provider_override(provider)


@pytest.mark.asyncio
async def test_unapproved_profiles_fail_closed_with_stable_code():
    for profile in ("lightgbm_sidecar", "oransim_legacy_hawkes"):
        with pytest.raises(PredictionRouteError) as raised:
            await predict_creation(_creation(), task_params={"prediction_profile": profile})
        assert raised.value.failure_source == "CONTENT_PREDICTION_PROFILE_UNSUPPORTED"


@pytest.mark.parametrize("source", ["mock", "synthetic", "fallback"])
@pytest.mark.asyncio
async def test_persona_non_llm_sources_fail_closed(source: str):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("world_model/predict"):
            return httpx.Response(200, json=_lightgbm_body())
        return httpx.Response(200, json=_persona_body(source=source))

    with pytest.raises(PredictionRouteError) as raised:
        await predict_creation(
            _creation(),
            task_params={"prediction_profile": "lightgbm_persona_accuracy"},
            llm_config=_provider(),
            base_url="http://oransim-test",
            transport=httpx.MockTransport(handler),
        )

    assert raised.value.failure_source == "persona_source_unsupported"
    assert raised.value.persona_source == source
    assert raised.value.persona_provenance[0]["provider"] == "deepseek"
    assert raised.value.persona_provenance[0]["provider_config_id"]
    assert raised.value.persona_provenance[0]["provider_source"] == "workspace_override"
    assert raised.value.persona_provenance[0]["persona_card_hash"]
    assert "persona_card" not in raised.value.persona_provenance[0]
    assert "must-never-persist" not in str(raised.value.persona_provenance)


@pytest.mark.asyncio
async def test_persona_timeout_fails_closed():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("world_model/predict"):
            return httpx.Response(200, json=_lightgbm_body())
        raise httpx.ReadTimeout("persona timeout", request=request)

    with pytest.raises(PredictionRouteError) as raised:
        await predict_creation(
            _creation(),
            task_params={"prediction_profile": "lightgbm_persona_accuracy"},
            llm_config=_provider(),
            base_url="http://oransim-test",
            transport=httpx.MockTransport(handler),
        )

    assert raised.value.failure_source == "persona_timeout"
    assert raised.value.persona_source == "llm"
    assert raised.value.persona_provenance[0]["model"] == "deepseek-v4-flash"


@pytest.mark.asyncio
async def test_persona_parse_failure_fails_closed():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("world_model/predict"):
            return httpx.Response(200, json=_lightgbm_body())
        return httpx.Response(200, json=_persona_body(souls=7))

    with pytest.raises(PredictionRouteError) as raised:
        await predict_creation(
            _creation(),
            task_params={"prediction_profile": "lightgbm_persona_accuracy"},
            llm_config=_provider(),
            base_url="http://oransim-test",
            transport=httpx.MockTransport(handler),
        )

    assert raised.value.failure_source == "persona_evidence_incomplete"
    assert raised.value.persona_source == "llm"
    assert raised.value.persona_provenance[0]["attempt_only"] is True


@pytest.mark.parametrize("top_level", [True, False])
@pytest.mark.asyncio
async def test_persona_explicit_parse_errors_fail_closed(top_level: bool):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("world_model/predict"):
            return httpx.Response(200, json=_lightgbm_body())
        return httpx.Response(200, json=_persona_body_with_parse_error(top_level=top_level))

    with pytest.raises(PredictionRouteError) as raised:
        await predict_creation(
            _creation(),
            task_params={"prediction_profile": "lightgbm_persona_accuracy"},
            llm_config=_provider(),
            base_url="http://oransim-test",
            transport=httpx.MockTransport(handler),
        )

    assert raised.value.failure_source == "persona_parse_error"
    assert raised.value.persona_provenance
    assert raised.value.persona_provenance[0]["attempt_only"] is True


@pytest.mark.parametrize("top_level", [True, False])
@pytest.mark.asyncio
async def test_persona_parse_errors_list_fail_closed(top_level: bool):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("world_model/predict"):
            return httpx.Response(200, json=_lightgbm_body())
        return httpx.Response(200, json=_persona_body_with_parse_errors_list(top_level=top_level))

    with pytest.raises(PredictionRouteError) as raised:
        await predict_creation(
            _creation(),
            task_params={"prediction_profile": "lightgbm_persona_accuracy"},
            llm_config=_provider(),
            base_url="http://oransim-test",
            transport=httpx.MockTransport(handler),
        )

    assert raised.value.failure_source == "persona_parse_error"


@pytest.mark.asyncio
async def test_completed_snapshot_persists_provenance_and_persona_hashes():
    creation = _creation()
    prediction = {
        "profile": "lightgbm_persona_accuracy",
        "mode": "lightgbm_persona",
        "status": "done",
        "model_version": LIGHTGBM_MODEL_VERSION,
        "feature_version": LIGHTGBM_FEATURE_VERSION,
        "input_snapshot_hash": "a" * 64,
        "persona_source": "llm",
        "per_platform": {"xhs": {"roi": 1.2}},
        PREDICTION_INTERNAL_INPUT: {"payload": {"total_budget": 1000}},
        PREDICTION_INTERNAL_PERSONA: [
            {
                "persona_id": "soul-1",
                "source": "llm",
                "provider": "deepseek",
                "model": "deepseek-v4-flash",
                "persona_card_hash": "b" * 64,
                "prompt_hash": "c" * 64,
                "persona_card": "raw-card-must-not-persist",
                "raw_response": "raw-provider-response-must-not-persist",
            }
        ],
    }

    class FakeSession:
        def add(self, snapshot):
            snapshot.id = snapshot.id or uuid4()

        async def flush(self):
            return None

    snapshot, public = await persist_prediction_result(
        FakeSession(), creation=creation, prediction=prediction
    )

    assert public["prediction_snapshot_id"] == str(snapshot.id)
    assert snapshot.profile == "lightgbm_persona_accuracy"
    assert snapshot.mode == "lightgbm_persona"
    assert snapshot.model_version == LIGHTGBM_MODEL_VERSION
    assert snapshot.feature_version == LIGHTGBM_FEATURE_VERSION
    assert snapshot.input_snapshot["payload"]["total_budget"] == 1000
    assert snapshot.persona_provenance[0]["source"] == "llm"
    assert snapshot.persona_provenance[0]["persona_card_hash"] == "b" * 64
    assert "persona_card" not in snapshot.persona_provenance[0]
    assert "raw_response" not in snapshot.persona_provenance[0]


@pytest.mark.asyncio
async def test_real_persona_records_safe_usage_latency_and_never_raw_content():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("world_model/predict"):
            return httpx.Response(200, json=_lightgbm_body())
        return httpx.Response(200, json=_persona_body())

    prediction = await predict_creation(
        _creation(),
        task_params={"prediction_profile": "lightgbm_persona_accuracy"},
        llm_config=_provider(),
        base_url="http://oransim-test",
        transport=httpx.MockTransport(handler),
    )
    evidence = prediction[PREDICTION_INTERNAL_PERSONA]

    assert len(evidence) == 8
    assert all(item["source"] == "llm" for item in evidence)
    assert all(item["parse_error_count"] == 0 for item in evidence)
    assert all(item["request_latency_ms"] >= 0 for item in evidence)
    assert evidence[0]["batch_cost_cny"] == 0.0123
    assert evidence[0]["batch_tokens"] == {"in": 828, "out": 188}
    serialized = str(evidence)
    assert "must-never-persist" not in serialized
    assert "runtime-only-secret" not in serialized
    assert "https://api.deepseek.com/v1" not in serialized


@pytest.mark.asyncio
async def test_prediction_snapshot_redacts_prompt_secret_endpoint_and_full_card():
    creation = _creation()
    error = PredictionRouteError(
        failure_source="persona_provider_invalid",
        profile="lightgbm_persona_accuracy",
        mode="lightgbm_persona",
        platform="xhs",
        input_snapshot={
            "task_params": {
                "prompt": "full private prompt",
                "api_key": "secret-key",
                "base_url": "https://secret.invalid/v1",
                "token": "secret-token",
                "persona_card": "full card",
                "provider_config_id": "safe-id",
            }
        },
        message="invalid",
    )

    class FakeSession:
        def add(self, snapshot):
            snapshot.id = snapshot.id or uuid4()

        async def flush(self):
            return None

    snapshot, _public = await persist_prediction_result(
        FakeSession(), creation=creation, error=error
    )
    serialized = str(snapshot.input_snapshot)
    assert "safe-id" in serialized
    assert "full private prompt" not in serialized
    assert "secret-key" not in serialized
    assert "secret.invalid" not in serialized
    assert "secret-token" not in serialized
    assert "full card" not in serialized


@pytest.mark.asyncio
async def test_failed_persona_snapshot_persists_stable_failure_source():
    creation = _creation()
    error = PredictionRouteError(
        failure_source="persona_timeout",
        profile="lightgbm_persona_accuracy",
        mode="lightgbm_persona",
        platform="xhs",
        input_snapshot={"payload": {"total_budget": 1000}},
        message="timed out",
        persona_provenance=[{"source": "llm", "provider": "deepseek", "model": "deepseek-v4-flash"}],
    )

    class FakeSession:
        def add(self, snapshot):
            snapshot.id = snapshot.id or uuid4()

        async def flush(self):
            return None

    snapshot, public = await persist_prediction_result(FakeSession(), creation=creation, error=error)

    assert snapshot.status == "failed"
    assert snapshot.failure_source == "persona_timeout"
    assert snapshot.persona_failure_reason == "persona_timeout"
    assert snapshot.persona_provenance[0]["provider"] == "deepseek"
    assert public["status"] == "failed"
    assert public["prediction_snapshot_id"] == str(snapshot.id)
    assert public["persona_provenance"][0]["provider"] == "deepseek"
    assert "roi_p50" not in public
    assert snapshot.prediction is None


@pytest.mark.asyncio
async def test_existing_publishing_binding_cannot_be_replaced():
    job = SimpleNamespace(id=uuid4())
    creation = _creation()
    existing = SimpleNamespace(
        publishing_job_id=job.id,
        platform="xhs",
        prediction_snapshot_id=uuid4(),
    )

    class Result:
        def scalar_one_or_none(self):
            return existing

    class FakeSession:
        async def execute(self, _statement):
            return Result()

    with pytest.raises(ValueError, match="prediction_snapshot_binding_immutable"):
        await freeze_publishing_prediction_snapshot(
            FakeSession(),
            job=job,
            creation=creation,
            platform="xhs",
            prediction_snapshot_id=uuid4(),
        )
