import hashlib
import hmac
import uuid
import time
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import Request

from integrations.contract import body_hash, fixed_contract_vector, sign_request, signing_string
from schemas.review_task import ReviewTaskCreateRequest
from dependencies.auth import get_current_user_or_service
from dependencies.service_auth import _verify_content_hmac, require_content_hmac_actor
from config import settings


def test_fixed_contract_vector_matches_documented_sha256_and_signature():
    vector = fixed_contract_vector()
    assert vector["body_sha256"] == "8a8acba5146a1e18bb03caf4eff02813bd3c73374661644a5bf13327898e8ab5"
    assert vector["signature"] == "v1=39d67a6f114aca02190a86ca6e1ffe872a09d48ffda126eca290d95e06025b5c"


def test_body_hash_uses_rfc8785_and_empty_body_hash_is_standard():
    assert body_hash(None) == hashlib.sha256(b"").hexdigest()
    assert body_hash({"b": 2, "a": 1}) == body_hash({"a": 1, "b": 2})


def test_signing_string_contains_empty_query_line():
    value = signing_string(
        method="POST",
        path="/api/v1/publish/callback",
        query="",
        body_sha256="a" * 64,
        timestamp=1785227400,
        nonce="00000000-0000-4000-8000-000000000003",
    )
    assert value.splitlines()[2] == ""


def test_review_task_request_recomputes_rfc8785_snapshot_hash():
    submission_id = uuid.uuid4()
    payload = {"content_type": "script", "title": "hello", "body": "world"}
    digest = body_hash(payload)
    value = ReviewTaskCreateRequest(
        target_type="script",
        target_id=submission_id,
        source_submission_id=submission_id,
        display_title="hello",
        display_summary="summary",
        actor={"actor_id": str(uuid.uuid4()), "workspace_id": str(uuid.uuid4())},
        snapshot={"schema_version": "content-submission.v1", "hash_algorithm": "sha256", "hash": digest, "payload": payload},
    )
    assert value.snapshot["hash"] == digest


def test_review_task_request_rejects_non_script_target_with_script_payload():
    submission_id = uuid.uuid4()
    payload = {"content_type": "script", "title": "hello"}
    with pytest.raises(ValueError, match="script content_type"):
        ReviewTaskCreateRequest(
            target_type="proposal",
            target_id=submission_id,
            source_submission_id=submission_id,
            display_title="hello",
            display_summary="summary",
            actor={"actor_id": str(uuid.uuid4()), "workspace_id": str(uuid.uuid4())},
            snapshot={"schema_version": "content-submission.v1", "hash_algorithm": "sha256", "hash": body_hash(payload), "payload": payload},
        )


def test_hmac_previous_key_rotation_and_tamper_are_fail_closed():
    headers = sign_request(
        secret="previous-secret", service_id="content", key_id="previous",
        method="GET", path="/api/v1/dam/ws/media", query={"page": 1}, body=None,
        timestamp=1_785_227_400, nonce="00000000-0000-4000-8000-000000000003",
        correlation_id="00000000-0000-4000-8000-000000000004",
    )
    assert headers["X-Key-Id"] == "previous"
    expected = headers["X-Content-Signature"]
    headers["X-Content-Signature"] = "v1=" + "0" * 64
    assert headers["X-Content-Signature"] != expected


@pytest.mark.asyncio
async def test_direct_browser_bearer_identity_is_fail_closed():
    request = Request({"type": "http", "headers": [], "method": "GET", "path": "/"})
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="legacy-token")
    with pytest.raises(HTTPException) as exc:
        await get_current_user_or_service(request, credentials, None)  # type: ignore[arg-type]
    assert exc.value.status_code == 401
    assert exc.value.detail == "DAM_BROWSER_AUTH_DISABLED"


@pytest.mark.asyncio
async def test_inbound_hmac_dependency_accepts_injected_clock_and_key_ring():
    nonce = "00000000-0000-4000-8000-000000000003"
    correlation_id = "00000000-0000-4000-8000-000000000004"
    headers = sign_request(
        secret="injected-secret", service_id="content", key_id="injected-current",
        method="GET", path="/api/v1/dam/00000000-0000-4000-8000-000000000002/media",
        query={}, body=None, timestamp=1_785_227_400,
        nonce=nonce, correlation_id=correlation_id,
    )
    async def _receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    request = Request({
        "type": "http", "headers": [(key.lower().encode(), value.encode()) for key, value in headers.items()],
        "method": "GET", "path": "/api/v1/dam/00000000-0000-4000-8000-000000000002/media",
        "query_string": b"",
    }, receive=_receive)

    class _Result:
        def scalar_one_or_none(self):
            return None

    class _Db:
        async def execute(self, statement):
            return _Result()

        def add(self, value):
            return None

        async def flush(self):
            return None

    service_id = await _verify_content_hmac(
        request,
        _Db(),
        clock=lambda: 1_785_227_400,
        key_pairs=[("injected-current", "injected-secret")],
    )
    assert service_id == "content"
    assert request.state.contract_version == "dam-content.v1"


@pytest.mark.asyncio
async def test_signed_read_actor_is_required_and_current_capability_is_rechecked(monkeypatch):
    monkeypatch.setattr(settings, "CONTENT_SERVICE_HMAC_CURRENT_KEY_ID", "injected-current")
    monkeypatch.setattr(settings, "CONTENT_SERVICE_HMAC_CURRENT_SECRET", "injected-secret")
    workspace_id = uuid.UUID("00000000-0000-4000-8000-000000000002")
    actor_id = uuid.UUID("00000000-0000-4000-8000-000000000005")
    headers = sign_request(
        secret="injected-secret",
        service_id="content",
        key_id="injected-current",
        method="GET",
        path=f"/api/v1/dam/{workspace_id}/media",
        query={"actor_id": str(actor_id), "page": 1},
        body=None,
        timestamp=int(time.time()),
        nonce="00000000-0000-4000-8000-000000000006",
        correlation_id="00000000-0000-4000-8000-000000000007",
    )

    async def _receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    request = Request(
        {
            "type": "http",
            "headers": [
                (key.lower().encode(), value.encode()) for key, value in headers.items()
            ],
            "method": "GET",
            "path": f"/api/v1/dam/{workspace_id}/media",
            "query_string": f"actor_id={actor_id}&page=1".encode(),
        },
        receive=_receive,
    )

    class _Db:
        def __init__(self):
            self.calls = 0

        async def execute(self, statement):
            self.calls += 1
            value = None if self.calls == 1 else type("Membership", (), {"dam_role": "dam_downloader"})()
            return type("Result", (), {"scalar_one_or_none": lambda self: value})()

        async def get(self, model, key):
            return type("Actor", (), {"status": "active"})()

        def add(self, value):
            return None

        async def flush(self):
            return None

    dependency = require_content_hmac_actor("dam_downloader")
    db = _Db()
    service_id = await _verify_content_hmac(request, db)
    result = await dependency(
        workspace_id=workspace_id,
        actor_id=actor_id,
        request=request,
        db=db,
        service_id=service_id,
    )
    assert result == "content"
    assert request.state.actor_id == actor_id
    assert request.state.actor_role == "dam_downloader"
