from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "dam_content_v1_contract.json"
_TEST_ROOT = Path(__file__).resolve()
OPENAPI_PATH = next(
    (
        parent / "docs/Content/api-contracts/openapi-schema.json"
        for parent in (_TEST_ROOT, *_TEST_ROOT.parents)
        if (parent / "docs/Content/api-contracts/openapi-schema.json").exists()
    ),
    Path("docs/Content/api-contracts/openapi-schema.json"),
)


def _fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_contract_fixture_freezes_all_content_and_dam_operations() -> None:
    fixture = _fixture()

    assert fixture["contract_version"] == "dam-content.v1"
    assert set(fixture["consumer_operations"]) == {
        *(f"D-{index:02d}" for index in range(1, 9)),
        "UPLOAD-CREATE",
        "UPLOAD-GET",
        "UPLOAD-CONFIRM",
    }
    assert set(fixture["provider_operations"]) == {f"C-{index:02d}" for index in range(1, 5)}
    assert fixture["provider_operations"]["C-01"] == {
        "method": "POST",
        "path": "/api/v1/publish/callback",
        "write": True,
    }
    assert fixture["provider_operations"]["C-02"] == {
        "method": "POST",
        "path": "/api/v1/integrations/dam/events",
        "write": True,
    }
    assert all(
        operation["path"].startswith("/api/v1/")
        for group in ("consumer_operations", "provider_operations")
        for operation in fixture[group].values()
    )


def test_contract_fixture_freezes_closed_states_and_errors() -> None:
    fixture = _fixture()

    assert fixture["enums"]["approval_callback"] == ["approved", "rejected"]
    assert fixture["enums"]["media_availability"] == ["available", "unavailable", "deleted"]
    assert fixture["state_machine"]["approval_status"]["confirmed"] == []
    assert fixture["state_machine"]["approval_status"]["rejected"] == []
    assert fixture["state_machine"]["availability"]["deleted"] == []
    assert fixture["error_codes"]["IDEMPOTENCY_PAYLOAD_CONFLICT"] == 409
    assert fixture["error_codes"]["SNAPSHOT_HASH_CONFLICT"] == 409


def test_contract_fixture_requires_new_job_for_changed_snapshot() -> None:
    invariant = _fixture()["snapshot_invariants"]

    assert invariant["target_id_equals_source_submission_id"] is True
    assert invariant["same_submission_different_hash"] == {
        "http_status": 409,
        "error_code": "SNAPSHOT_HASH_CONFLICT",
        "requires_new_publishing_job_id": True,
    }


def test_contract_hmac_fixed_vector_is_byte_exact() -> None:
    vector = _fixture()["hmac_vector"]
    body_hash = hashlib.sha256(vector["canonical_body"].encode("utf-8")).hexdigest()
    signing_string = "\n".join(
        [
            vector["method"],
            vector["path"],
            vector["canonical_query"],
            body_hash,
            str(vector["timestamp"]),
            vector["nonce"],
        ]
    )
    signature = hmac.new(
        vector["secret"].encode("utf-8"),
        signing_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    assert body_hash == vector["body_sha256"]
    assert f"v1={signature}" == vector["signature"]


def test_content_openapi_snapshot_includes_only_the_new_content_owned_surfaces() -> None:
    from fastapi import FastAPI

    from app.api.health import health_router
    from app.api.router import api_router

    runtime_app = FastAPI()
    runtime_app.include_router(api_router, prefix="/api/v1")
    runtime_app.include_router(health_router)
    runtime = runtime_app.openapi()
    documented = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    expected = {
        "/api/v1/assets/dam-references": {"post"},
        "/api/v1/assets/dam-candidates": {"get"},
        "/api/v1/publish/dam-integration-status": {"get"},
        "/api/v1/publish/finished-videos": {"get"},
        "/api/v1/publish/finished-videos/{video_id}": {"get"},
        "/api/v1/publish/jobs/from-dam-finished-video": {"post"},
        "/api/v1/integrations/dam/events": {"post"},
    }

    assert documented["paths"] == runtime["paths"]
    for path, methods in expected.items():
        assert set(documented["paths"][path]) == methods
    assert "InboundDamReceipt" not in documented["components"]["schemas"]
    assert "DAM_CALLBACK_KEY" not in json.dumps(documented)
    assert "DAM_REVIEW_TASKS_PATH" not in json.dumps(documented)
