from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path

import pytest


def _golden_seed_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "golden_seed.py"
    spec = importlib.util.spec_from_file_location("golden_seed_test_module", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_private_provider_material_is_required_and_not_normalized_into_source(tmp_path: Path):
    golden_seed = _golden_seed_module()
    secret_file = tmp_path / "providers.env"
    secret_file.write_text(
        "\n".join(
            (
                "GOLDEN_SEED_CODEX_API_KEY=test-codex-key",
                "GOLDEN_SEED_CODEX_BASE_URL=https://example.invalid/v1",
                "GOLDEN_SEED_CODEX_MODEL=test-text-model",
                "GOLDEN_SEED_IMAGE_PROVIDER=test-image-provider",
                "GOLDEN_SEED_IMAGE_API_KEY=test-image-key",
                "GOLDEN_SEED_IMAGE_BASE_URL=https://images.example.invalid",
                "GOLDEN_SEED_IMAGE_MODEL=test-image-model",
                "GOLDEN_SEED_ACCOUNT_PASSWORD=Passw0rd!",
            )
        ),
        encoding="utf-8",
    )

    values = golden_seed.load_private_secrets(secret_file)

    assert values.codex_base_url == "https://example.invalid/v1"
    assert values.image_model == "test-image-model"
    assert values.image_provider == "test-image-provider"
    assert values.account_password == "Passw0rd!"
    assert "test-codex-key" not in repr(values)
    assert "test-image-key" not in repr(values)


def test_private_provider_material_fails_closed_when_required_value_is_missing(tmp_path: Path):
    golden_seed = _golden_seed_module()
    secret_file = tmp_path / "providers.env"
    secret_file.write_text("GOLDEN_SEED_CODEX_API_KEY=only-one-value\n", encoding="utf-8")

    with pytest.raises(golden_seed.GoldenSeedError, match="Provider"):
        golden_seed.load_private_secrets(secret_file)


def test_embedded_business_ids_are_rekeyed_without_inspecting_content():
    golden_seed = _golden_seed_module()
    old = uuid.uuid4()
    new = uuid.uuid4()

    result = golden_seed._remap_json(
        {"id": str(old), "nested": [old, {"unchanged": "business-text"}]},
        {old: new},
    )

    assert result["id"] == str(new)
    assert result["nested"][0] == new
    assert result["nested"][1]["unchanged"] == "business-text"


def test_runtime_system_task_runs_are_not_treated_as_historical_fixture_data():
    golden_seed = _golden_seed_module()
    assert golden_seed._is_historical_task_run(type("Row", (), {"entity_type": "offer"})())
    assert not golden_seed._is_historical_task_run(type("Row", (), {"entity_type": "system"})())


@pytest.mark.asyncio
async def test_golden_marker_is_looked_up_by_business_key_not_uuid_primary_key():
    golden_seed = _golden_seed_module()

    class _Result:
        def scalar_one_or_none(self):
            return None

    class _DB:
        async def execute(self, _statement):
            return _Result()

        async def get(self, *_args):
            raise AssertionError("SystemSetting business key must not use Session.get")

    assert await golden_seed._golden_marker(_DB()) is None
