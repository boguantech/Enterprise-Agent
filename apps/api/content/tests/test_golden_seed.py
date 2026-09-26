from __future__ import annotations

import importlib.util
import sys
import textwrap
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
                "GOLDEN_SEED_TEXT_PROVIDER=deepseek",
                "GOLDEN_SEED_TEXT_API_KEY=test-text-key",
                "GOLDEN_SEED_TEXT_BASE_URL=https://example.invalid/v1",
                "GOLDEN_SEED_TEXT_MODEL=test-text-model",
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

    assert values.text_provider == "deepseek"
    assert values.text_base_url == "https://example.invalid/v1"
    assert values.image_model == "test-image-model"
    assert values.image_provider == "test-image-provider"
    assert values.account_password == "Passw0rd!"
    assert "test-text-key" not in repr(values)
    assert "test-image-key" not in repr(values)


def test_private_provider_material_fails_closed_when_required_value_is_missing(tmp_path: Path):
    golden_seed = _golden_seed_module()
    secret_file = tmp_path / "providers.env"
    secret_file.write_text("GOLDEN_SEED_TEXT_API_KEY=only-one-value\n", encoding="utf-8")

    with pytest.raises(golden_seed.GoldenSeedError, match="Provider"):
        golden_seed.load_private_secrets(secret_file)


def test_golden_seed_binds_text_and_asset_tagging_to_one_provider():
    golden_seed = _golden_seed_module()

    assert ("knowledge", "text_llm") in golden_seed.GOLDEN_SCENE_BINDINGS
    assert ("asset_tagging", "vision_llm") in golden_seed.GOLDEN_SCENE_BINDINGS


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


def test_verify_forbids_orphan_and_stalled_task_runs_not_mere_presence():
    """The gate tests reference integrity, not the absence of TaskRuns.

    Asserting "zero non-system TaskRuns" cannot hold once the D14-D32 dataset
    exists: D19 makes it post-hoc, D27 calls Oransim for real and D32 drives the
    review chain, each of which enqueues a TaskRun by construction.  Deleting
    those rows to satisfy the old predicate would also flip the owning
    creations' reported ``prediction_status`` from ``completed`` to ``pending``
    (``api/creations.py``), i.e. fabricate state.  This test pins the corrected
    predicate so the old one cannot be reintroduced.
    """
    import inspect

    golden_seed = _golden_seed_module()
    source = inspect.getsource(golden_seed.verify)
    assert "_orphan_task_runs" in source
    assert "不得保留孤儿 TaskRun" in source
    assert "不得保留未终态的 TaskRun" in source
    # The predicate removed for being structurally unsatisfiable.
    assert "不得保留历史 TaskRun" not in source


def test_every_task_run_entity_type_is_registered_for_integrity_checks():
    """A new task-backed entity must be registered, not silently unchecked."""
    golden_seed = _golden_seed_module()
    assert set(golden_seed.TASK_RUN_ENTITY_MODELS) == {
        "asset",
        "brandkit",
        "creation",
        "image_generation_job",
        "offer",
        "platform_account",
        "publish_job",
    }


def test_unresolved_task_run_entity_type_is_reported_not_fatal():
    """An unknown entity_type must not fail the gate.

    Raising on an unregistered type makes the gate fail whenever a new
    task-backed entity is introduced -- a false alarm, and the same class of
    defect as the "zero non-system TaskRuns" rule this check replaced (see
    decision 13).  The map can only widen the check, so an unknown type means
    "not verified", which belongs in the report, not in an exception.
    """
    import ast
    import inspect

    golden_seed = _golden_seed_module()
    helper = inspect.getsource(golden_seed._orphan_task_runs)
    # Inspect the AST rather than the text: the docstring legitimately discusses
    # what *would* raise, so a substring check would match prose, not code.
    tree = ast.parse(textwrap.dedent(helper))
    raises = [node for node in ast.walk(tree) if isinstance(node, ast.Raise)]
    assert not raises, "unknown types must be returned, not raised"
    # It must return both the orphans and the unresolved types.
    returns = [node for node in ast.walk(tree) if isinstance(node, ast.Return) and node.value]
    assert returns, "must return (orphans, unresolved)"
    assert isinstance(returns[-1].value, ast.Tuple)

    verify_source = inspect.getsource(golden_seed.verify)
    assert "unresolved_task_run_types" in verify_source
    # The report key must be present so an auditor can see the gap.
    assert '"unresolved_task_run_types"' in verify_source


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
