from __future__ import annotations

import os
import json
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

# The shared shell may export a synchronous PostgreSQL URL.  These tests only
# exercise pure settings/provider functions, but importing the API dependency
# module creates the async engine, so keep collection deterministic without
# changing the user's environment or requiring a live database.
if not os.environ.get("DATABASE_URL", "").startswith(("postgresql+asyncpg://", "sqlite+aiosqlite://")):
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.setting import _require_workspace_switch
from app.application import setting_service
from app.schemas.setting import (
    PREDICTION_PROFILE_DEFAULT,
    PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE,
    PredictionProviderMetadata,
    PredictionSettingsUpdate,
)
from app.schemas.prediction import PredictionProfile


def test_prediction_profile_contract_has_two_approved_values_and_fast_default():
    assert PREDICTION_PROFILE_DEFAULT.value == "lightgbm_fast"
    assert setting_service.validate_prediction_profile("lightgbm_fast") == "lightgbm_fast"
    assert setting_service.validate_prediction_profile("lightgbm_persona_accuracy") == "lightgbm_persona_accuracy"


def test_unknown_prediction_profile_has_stable_422_code():
    with pytest.raises(HTTPException) as error:
        setting_service.validate_prediction_profile("lightgbm_primary")

    assert error.value.status_code == 422
    assert error.value.detail["code"] == PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE
    assert error.value.detail["allowed"] == ["lightgbm_fast", "lightgbm_persona_accuracy"]


def test_prediction_update_rejects_technical_oransim_fields():
    with pytest.raises(ValidationError):
        PredictionSettingsUpdate(llm_mode="mock")


@pytest.mark.parametrize(
    "field",
    [
        "api_key",
        "base_url",
        "token",
        "prompt",
        "population",
        "pop_size",
        "lifecycle",
        "lifecycle_days",
        "stream",
        "temperature",
        "max_tokens",
        "credential",
    ],
)
def test_workspace_prediction_update_extra_forbids_secrets_and_runtime_fields(field: str):
    with pytest.raises(ValidationError):
        PredictionSettingsUpdate(**{field: "must-not-be-stored"})


@pytest.mark.asyncio
async def test_settings_service_rejects_secret_dict_before_any_database_read():
    class NoWriteDB:
        async def execute(self, *_args, **_kwargs):
            raise AssertionError("database read must not occur")

        def add(self, _value):
            raise AssertionError("database write must not occur")

    with pytest.raises(HTTPException) as error:
        await setting_service.update_workspace_prediction_settings(
            NoWriteDB(),
            uuid.UUID("11111111-1111-4111-8111-111111111111"),
            {"provider_config_id": str(uuid.uuid4()), "api_key": "secret"},
        )
    assert error.value.status_code == 422
    assert error.value.detail["code"] == "CONTENT_PREDICTION_SETTINGS_FIELD_FORBIDDEN"
    assert error.value.detail["fields"] == ["api_key"]


@pytest.mark.asyncio
async def test_missing_scene_fails_closed_and_explicit_bad_scene_does_not_fallback():
    class ScalarResult:
        def __init__(self, value):
            self.value = value

        def scalar_one_or_none(self):
            return self.value

    class FakeDB:
        def __init__(self, values):
            self.values = list(values)

        async def execute(self, _statement):
            if not self.values:
                raise AssertionError("unexpected provider fallback")
            return ScalarResult(self.values.pop(0))

    resolved = await setting_service.get_llm_config_for_scene(
        FakeDB([None]), "oransim_prediction", "text_llm"
    )
    assert resolved is None

    bad_scene = SimpleNamespace(config_id=uuid.uuid4(), model_name="scene-model")
    assert (
        await setting_service.get_llm_config_for_scene(
            FakeDB([bad_scene, None]), "oransim_prediction", "text_llm"
        )
        is None
    )


@pytest.mark.asyncio
async def test_prediction_defaults_do_not_select_unrelated_active_provider_when_scene_missing(
    monkeypatch,
):
    """The governed prediction scene is the sole global provider source."""

    async def no_setting(_db, _key):
        return None

    async def missing_scene(_db, _scene, _model_type):
        return None

    async def forbidden_fallback(_db):
        raise AssertionError("prediction settings must not query unrelated active credentials")

    monkeypatch.setattr(setting_service, "_read_system_setting", no_setting)
    monkeypatch.setattr(setting_service, "get_llm_config_for_scene", missing_scene)
    monkeypatch.setattr(setting_service, "get_active_llm_config", forbidden_fallback)

    result = await setting_service.get_prediction_defaults(object())

    assert result.effective_provider is None
    assert result.provider_config_id is None
    assert result.provider_model is None


@pytest.mark.asyncio
async def test_workspace_override_inherits_unspecified_global_field(monkeypatch):
    workspace_id = uuid.UUID("11111111-1111-4111-8111-111111111111")

    async def fake_read(_db, key: str):
        if key == setting_service.PREDICTION_DEFAULTS_KEY:
            return SimpleNamespace(
                value={
                    "persona_ai_enabled": True,
                    "prediction_profile": "oransim_legacy_hawkes",
                }
            )
        if key == setting_service._prediction_workspace_key(workspace_id):
            return SimpleNamespace(value={"prediction_profile": "oransim_legacy_hawkes"})
        return None

    monkeypatch.setattr(setting_service, "_read_system_setting", fake_read)
    async def fake_provider_state(_db):
        return {}, None

    monkeypatch.setattr(setting_service, "_global_prediction_provider_state", fake_provider_state)
    result = await setting_service.get_workspace_prediction_settings(object(), workspace_id)

    assert result.source == "workspace_override"
    assert result.persona_ai_enabled is True
    assert result.prediction_profile.value == "lightgbm_fast"
    assert result.override is not None
    assert result.override.persona_ai_enabled is None


@pytest.mark.asyncio
async def test_two_workspaces_keep_override_and_global_provider_sources_separate(monkeypatch):
    workspace_a = uuid.UUID("11111111-1111-4111-8111-111111111111")
    workspace_b = uuid.UUID("22222222-2222-4222-8222-222222222222")
    global_config_id = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    override_config_id = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")

    async def fake_read(_db, key: str):
        if key == setting_service.PREDICTION_DEFAULTS_KEY:
            return SimpleNamespace(
                value={
                    "persona_ai_enabled": True,
                    "prediction_profile": "lightgbm_persona_accuracy",
                }
            )
        if key == setting_service._prediction_workspace_key(workspace_a):
            return SimpleNamespace(
                value={
                    "provider_config_id": str(override_config_id),
                    "provider_model": "workspace-model",
                }
            )
        return None

    global_metadata = PredictionProviderMetadata(
        config_id=str(global_config_id),
        provider="deepseek",
        model="global-model",
        source="global_scene_default",
    )

    async def fake_provider_state(_db):
        return (
            {
                "provider_config_id": str(global_config_id),
                "provider_model": "global-model",
            },
            global_metadata,
        )

    async def fake_approved(
        _db,
        provider_config_id,
        provider_model=None,
        *,
        source="workspace_override",
        workspace_id=None,
    ):
        return setting_service.ResolvedLLMConfig(
            id=uuid.UUID(str(provider_config_id)),
            label="Workspace Provider",
            provider="deepseek",
            api_key="runtime-only",
            base_url="https://provider.invalid/v1",
            model_name=provider_model or "workspace-model",
            is_active=True,
            is_approved=True,
        source=source,
        )

    monkeypatch.setattr(setting_service, "_read_system_setting", fake_read)
    monkeypatch.setattr(setting_service, "_global_prediction_provider_state", fake_provider_state)
    monkeypatch.setattr(setting_service, "_get_approved_provider", fake_approved)

    result_a = await setting_service.get_workspace_prediction_settings(object(), workspace_a)
    result_b = await setting_service.get_workspace_prediction_settings(object(), workspace_b)

    assert result_a.source == "workspace_override"
    assert result_a.effective_provider is not None
    assert result_a.effective_provider.config_id == str(override_config_id)
    assert result_a.effective_provider.source == "workspace_override"
    assert result_b.source == "global_default"
    assert result_b.effective_provider == global_metadata
    assert "api_key" not in result_a.model_dump_json()
    assert "base_url" not in result_a.model_dump_json()


@pytest.mark.asyncio
async def test_workspace_provider_reference_passes_explicit_workspace_authorization(monkeypatch):
    workspace_id = uuid.UUID("33333333-3333-4333-8333-333333333333")
    config_id = uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
    captured: dict[str, object] = {}

    async def fake_approved(
        _db,
        provider_config_id,
        provider_model=None,
        *,
        source="workspace_override",
        workspace_id=None,
    ):
        captured.update(
            provider_config_id=provider_config_id,
            provider_model=provider_model,
            source=source,
            workspace_id=workspace_id,
        )
        return setting_service.ResolvedLLMConfig(
            id=config_id,
            label="Authorized Provider",
            provider="openai",
            api_key="runtime-only",
            base_url="https://provider.invalid/v1",
            model_name=provider_model or "model",
            is_active=True,
            is_approved=True,
            source=source,
        )

    async def fake_read(_db, key: str):
        return None

    class FakeDB:
        def add(self, _value):
            return None

        async def flush(self):
            return None

    monkeypatch.setattr(setting_service, "_read_system_setting", fake_read)
    monkeypatch.setattr(setting_service, "_get_approved_provider", fake_approved)
    monkeypatch.setattr(
        setting_service,
        "get_workspace_prediction_settings",
        AsyncMock(
            return_value=SimpleNamespace(
                source="workspace_override",
                override=PredictionSettingsUpdate(
                    provider_config_id=str(config_id), provider_model="model"
                ),
                effective_provider=None,
                effective=SimpleNamespace(
                    persona_ai_enabled=False,
                    prediction_profile=PredictionProfile.LIGHTGBM_FAST,
                    provider_config_id=str(config_id),
                    provider_model="model",
                ),
                persona_ai_enabled=False,
                prediction_profile=PredictionProfile.LIGHTGBM_FAST,
                provider_config_id=str(config_id),
                provider_model="model",
            )
        ),
    )

    await setting_service.update_workspace_prediction_settings(
        FakeDB(),
        workspace_id,
        PredictionSettingsUpdate(
            provider_config_id=str(config_id), provider_model="model"
        ),
    )

    assert captured == {
        "provider_config_id": str(config_id),
        "provider_model": "model",
        "source": "workspace_override",
        "workspace_id": workspace_id,
    }


@pytest.mark.asyncio
async def test_prediction_provider_resolution_does_not_fallback_to_unrelated_active_config(monkeypatch):
    workspace_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    settings = SimpleNamespace(
        provider_config_id=None,
        provider_model=None,
        prediction_profile=PredictionProfile.LIGHTGBM_PERSONA_ACCURACY,
        persona_ai_enabled=True,
        override=None,
    )
    monkeypatch.setattr(setting_service, "get_workspace_prediction_settings", AsyncMock(return_value=settings))
    monkeypatch.setattr(setting_service, "get_llm_config_for_scene", AsyncMock(return_value=None))
    unrelated_active = AsyncMock(side_effect=AssertionError("unrelated active fallback queried"))
    monkeypatch.setattr(setting_service, "get_active_llm_config", unrelated_active)

    with pytest.raises(HTTPException) as error:
        await setting_service.resolve_prediction_llm_config(object(), workspace_id)
    assert error.value.status_code == 422
    assert error.value.detail["code"] == setting_service.PREDICTION_PROVIDER_UNAVAILABLE_ERROR_CODE
    unrelated_active.assert_not_awaited()


@pytest.mark.asyncio
async def test_explicit_empty_workspace_provider_reference_fails_closed(monkeypatch):
    workspace_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    settings = SimpleNamespace(
        provider_config_id=None,
        provider_model=None,
        prediction_profile=PredictionProfile.LIGHTGBM_PERSONA_ACCURACY,
        persona_ai_enabled=True,
        override=PredictionSettingsUpdate(provider_config_id=""),
    )
    monkeypatch.setattr(setting_service, "get_workspace_prediction_settings", AsyncMock(return_value=settings))
    approved = AsyncMock(side_effect=HTTPException(status_code=422, detail={"code": "CONTENT_PREDICTION_PROVIDER_UNAVAILABLE"}))
    monkeypatch.setattr(setting_service, "_get_approved_provider", approved)
    monkeypatch.setattr(setting_service, "get_llm_config_for_scene", AsyncMock(side_effect=AssertionError("scene fallback")))

    with pytest.raises(HTTPException) as error:
        await setting_service.resolve_prediction_llm_config(object(), workspace_id)
    assert error.value.status_code == 422
    approved.assert_awaited_once()
    assert approved.await_args.args[1] == ""


@pytest.mark.asyncio
async def test_legacy_oransim_backfill_copies_business_fields_without_deleting_old_key(monkeypatch):
    legacy_key = setting_service.LEGACY_ORANSIM_SETTINGS_KEY
    reads = {setting_service.PREDICTION_DEFAULTS_KEY: None}
    reads[legacy_key] = SimpleNamespace(
        value={
            "use_llm_per_workspace": {
                "11111111-1111-4111-8111-111111111111": True,
            }
        }
    )

    async def fake_read(_db, key: str):
        return reads.get(key)

    class FakeDB:
        def __init__(self):
            self.added = []

        def add(self, value):
            self.added.append(value)

        async def flush(self):
            return None

    monkeypatch.setattr(setting_service, "_read_system_setting", fake_read)
    db = FakeDB()
    assert await setting_service.migrate_legacy_oransim_settings(db) is True
    assert [item.key for item in db.added] == [
        "prediction.defaults.v1",
        "prediction.workspace.v1:11111111-1111-4111-8111-111111111111",
    ]
    assert db.added[0].value == {
        "persona_ai_enabled": False,
        "prediction_profile": "lightgbm_fast",
    }
    assert db.added[1].value == {"persona_ai_enabled": True}
    assert reads[legacy_key] is not None


def test_workspace_prediction_requires_explicit_selected_workspace_header():
    workspace_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    _require_workspace_switch(
        SimpleNamespace(headers={"x-workspace-id": str(workspace_id)}),
        workspace_id,
    )

    with pytest.raises(HTTPException) as error:
        _require_workspace_switch(SimpleNamespace(headers={}), workspace_id)
    assert error.value.status_code == 403
    assert error.value.detail["code"] == "CONTENT_WORKSPACE_SCOPE_REQUIRED"


def test_prediction_openapi_forbids_extra_fields_and_exposes_only_business_scope():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    components = schema["components"]["schemas"]
    update = components["PredictionBusinessSettingsUpdate"]
    response = components["PredictionBusinessSettingsResponse"]

    assert update["additionalProperties"] is False
    assert set(update["properties"]) == {
        "persona_ai_enabled",
        "prediction_profile",
    }
    assert not ({"provider_config_id", "provider_model", "api_key", "base_url", "token", "prompt", "population", "lifecycle"} & set(update["properties"]))
    assert set(response["properties"]) == {"persona_ai_enabled", "prediction_profile", "effective", "source", "override"}

    workspace_path = schema["paths"]["/api/v1/workspaces/{workspace_id}/settings/prediction"]
    for operation in ("get", "patch", "delete"):
        headers = {
            parameter["name"]
            for parameter in workspace_path[operation]["parameters"]
            if parameter["in"] == "header"
        }
        assert "X-Workspace-ID" in headers
