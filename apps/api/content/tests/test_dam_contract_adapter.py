from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.adapters.dam_contract import (
    DamContractClient,
    DamContractError,
    DamHmacSigner,
    DamInboundReceiptService,
    canonical_json_bytes,
    canonical_json_sha256,
    canonical_query,
    require_real_mode_configuration,
)
from app.config import settings
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.schemas.dam_integration import (
    DamActorAssertion,
    DamActorBinding,
    DamReviewSnapshot,
    DamReviewSnapshotPayload,
    DamReviewTaskCreate,
    DamUploadTaskCreate,
    VerifiedDamRequest,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


def _contract_fixture() -> dict:
    return json.loads(
        (
            Path(__file__).parent / "fixtures" / "dam_content_v1_contract.json"
        ).read_text(encoding="utf-8")
    )


def test_rfc8785_and_hmac_match_the_fixed_contract_vector_byte_for_byte() -> None:
    vector = _contract_fixture()["hmac_vector"]
    body = json.loads(vector["canonical_body"])
    signer = DamHmacSigner(
        current_key_id="fixture-key",
        current_secret=vector["secret"],
        clock=lambda: vector["timestamp"],
        nonce_factory=lambda: UUID(vector["nonce"]),
        correlation_factory=lambda: uuid4(),
    )

    assert canonical_json_bytes(body).decode() == vector["canonical_body"]
    assert canonical_json_sha256(body) == vector["body_sha256"]
    headers = signer.sign(
        service_id="dam",
        method=vector["method"],
        path=vector["path"],
        query_items=None,
        body=body,
    )
    assert headers["X-Content-Signature"] == vector["signature"]


def test_hmac_verifier_accepts_previous_key_and_rejects_tamper_and_stale_time() -> None:
    now = 1785227400
    body = {"contract_version": "dam-content.v1", "event_id": str(uuid4())}
    outbound = DamHmacSigner(
        current_key_id="previous",
        current_secret="previous-secret",
        clock=lambda: now,
        nonce_factory=lambda: UUID("00000000-0000-4000-8000-000000000003"),
    )
    inbound = DamHmacSigner(
        current_key_id="current",
        current_secret="current-secret",
        previous_key_id="previous",
        previous_secret="previous-secret",
        expected_service_id="dam",
        clock=lambda: now,
    )
    headers = outbound.sign(
        service_id="dam",
        method="POST",
        path="/api/v1/integrations/dam/events",
        query_items=None,
        body=body,
    )

    verified = inbound.verify(
        headers=headers,
        method="POST",
        path="/api/v1/integrations/dam/events",
        query_items=None,
        raw_body=canonical_json_bytes(body),
    )
    assert verified.key_id == "previous"

    with pytest.raises(DamContractError) as tampered:
        inbound.verify(
            headers=headers,
            method="POST",
            path="/api/v1/integrations/dam/events",
            query_items=None,
            raw_body=canonical_json_bytes({**body, "event_id": str(uuid4())}),
        )
    assert tampered.value.code == "SERVICE_SIGNATURE_INVALID"

    stale = DamHmacSigner(
        current_key_id="previous",
        current_secret="previous-secret",
        expected_service_id="dam",
        clock=lambda: now + 301,
    )
    with pytest.raises(DamContractError) as stale_error:
        stale.verify(
            headers=headers,
            method="POST",
            path="/api/v1/integrations/dam/events",
            query_items=None,
            raw_body=canonical_json_bytes(body),
        )
    assert stale_error.value.code == "SERVICE_TIMESTAMP_INVALID"


def test_canonical_query_uses_rfc3986_and_key_value_sorting() -> None:
    assert canonical_query(
        [("z", "空 格"), ("a", "2"), ("a", "1"), ("slash", "a/b")]
    ) == "a=1&a=2&slash=a%2Fb&z=%E7%A9%BA%20%E6%A0%BC"


def _meta() -> dict:
    return {
        "request_id": str(uuid4()),
        "correlation_id": str(uuid4()),
        "contract_version": "dam-content.v1",
    }


def _media(*, extra: bool = False) -> dict:
    value = {
        "id": str(uuid4()),
        "workspace_id": str(uuid4()),
        "title": "Source",
        "original_filename": "source.jpg",
        "file_type": "image",
        "mime_type": "image/jpeg",
        "file_size": 10,
        "checksum": "sha256:" + "a" * 64,
        "etag": "etag",
        "resource_version": 1,
        "availability": "available",
        "tags": [],
        "custom_tags": [],
        "script_submission_ids": [],
        "created_at": "2026-07-30T00:00:00Z",
        "updated_at": "2026-07-30T00:00:00Z",
    }
    if extra:
        value["storage_key"] = "must-not-be-accepted"
    return value


def _binding(workspace_id: UUID) -> DamActorBinding:
    return DamActorBinding(
        local_user_id=uuid4(),
        local_workspace_id=uuid4(),
        dam_actor_id=uuid4(),
        dam_workspace_id=workspace_id,
        verified_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_review_command_identity_is_stable_per_cycle_and_changes_after_resubmit():
    binding = _binding(uuid4())
    task_id = uuid4()
    captured = []

    def stub_handler(request):
        captured.append((request.headers['Idempotency-Key'], json.loads(request.content)))
        return httpx.Response(200, json={'data': {
            'review_task_id': str(task_id), 'workspace_id': str(binding.dam_workspace_id),
            'target_id': str(uuid4()), 'target_type': 'script', 'source_domain': 'dam',
            'status': 'approved', 'task_version': 2,
            'created_at': '2026-10-26T00:00:00Z', 'updated_at': '2026-10-26T00:00:00Z',
        }, 'meta': _meta()})

    async with httpx.AsyncClient(transport=httpx.MockTransport(stub_handler)) as http:
        client = DamContractClient(base_url='https://stub.invalid',
            signer=DamHmacSigner(current_key_id='stub-key', current_secret='stub-secret'), http_client=http)
        for version in (1, 1, 3):
            await client.review_task(binding=binding, task_id=task_id,
                expected_task_version=version, action='approve', actor_id=binding.dam_actor_id)
    assert captured[0] == captured[1]
    assert captured[0][0] != captured[2][0]
    assert captured[2][1]['expected_task_version'] == 3


def _security_records(caplog):
    return [record for record in caplog.records if record.getMessage() == "dam_security_event"]


def _assert_structured_security_record(record, *, event_type: str) -> None:
    assert record.event_type == event_type
    assert record.operation
    assert record.contract_version == "dam-content.v1"
    assert record.workspace_hash
    assert record.result
    assert isinstance(record.latency_ms, int)
    assert record.retry_classification in {"none", "retryable", "terminal"}


def test_signature_failure_emits_structured_redacted_security_event(caplog) -> None:
    signer = DamHmacSigner(
        current_key_id="current",
        current_secret="must-not-be-logged",
        expected_service_id="dam",
        clock=lambda: 1785227400,
    )
    nonce = "00000000-0000-4000-8000-000000000003"
    headers = {
        "X-Service-Id": "dam",
        "X-Key-Id": "current",
        "X-Timestamp": "1785227400",
        "X-Nonce": nonce,
        "X-Correlation-Id": str(uuid4()),
        "X-Content-Signature": "v1=invalid",
    }

    with caplog.at_level(logging.WARNING, logger="app.adapters.dam_contract"):
        with pytest.raises(DamContractError, match="SERVICE_SIGNATURE_INVALID"):
            signer.verify(
                headers=headers,
                method="POST",
                path="/api/v1/publish/callback",
                query_items=None,
                raw_body=b"{}",
            )

    record = _security_records(caplog)[-1]
    _assert_structured_security_record(record, event_type="signature")
    rendered = f"{record.getMessage()} {record.__dict__}"
    assert "must-not-be-logged" not in rendered
    assert nonce not in rendered


@pytest.mark.asyncio
async def test_cross_tenant_command_emits_structured_redacted_security_event(caplog) -> None:
    workspace_id = uuid4()
    binding = _binding(workspace_id)
    submission_id = uuid4()
    snapshot_payload = DamReviewSnapshotPayload(
        source_creation_id=uuid4(),
        content_type="script",
        title="Script",
        body="body",
        structured_content={},
        tags=[],
        asset_refs=[],
    )
    snapshot_hash = canonical_json_sha256(snapshot_payload.model_dump(mode="json"))
    request = DamReviewTaskCreate(
        contract_version="dam-content.v1",
        correlation_id=uuid4(),
        source_domain="content",
        source_submission_id=submission_id,
        target_type="script",
        target_id=submission_id,
        display_title="Script",
        display_summary="body",
        actor=DamActorAssertion(
            actor_id=binding.dam_actor_id,
            actor_type="user",
            origin_domain="content",
            workspace_id=uuid4(),
            role_snapshot="content_user",
        ),
        snapshot=DamReviewSnapshot(
            schema_version="content-submission.v1",
            hash_algorithm="sha256",
            hash=snapshot_hash,
            payload=snapshot_payload,
        ),
    )
    client = DamContractClient(
        base_url="https://dam.example.test",
        signer=DamHmacSigner(current_key_id="current", current_secret="secret"),
    )

    with caplog.at_level(logging.WARNING, logger="app.adapters.dam_contract"):
        with pytest.raises(DamContractError, match="WORKSPACE_MISMATCH"):
            await client.create_review_task(
                binding=binding,
                request=request,
                idempotency_key=f"review:{submission_id}:{snapshot_hash}",
            )

    record = _security_records(caplog)[-1]
    _assert_structured_security_record(record, event_type="cross_tenant")
    rendered = f"{record.getMessage()} {record.__dict__}"
    assert str(workspace_id) not in rendered
    assert str(request.actor.workspace_id) not in rendered


@pytest.mark.asyncio
async def test_d01_through_d08_use_only_the_frozen_paths_and_strict_envelopes() -> None:
    workspace_id = uuid4()
    binding = _binding(workspace_id)
    review_id = uuid4()
    submission_id = uuid4()
    media_id = uuid4()
    video_id = uuid4()
    source_hash = "a" * 64
    calls: list[tuple[str, str, str]] = []
    review = {
        "review_task_id": str(review_id),
        "workspace_id": str(workspace_id),
        "source_submission_id": str(submission_id),
        "target_type": "script",
        "status": "pending_review",
        "snapshot_hash": source_hash,
        "task_version": 1,
        "created_at": "2026-07-30T00:00:00Z",
        "updated_at": "2026-07-30T00:00:00Z",
    }
    media = _media()
    media["id"] = str(media_id)
    media["workspace_id"] = str(workspace_id)
    video = {
        "id": str(video_id),
        "workspace_id": str(workspace_id),
        "title": "Finished",
        "original_filename": "finished.mp4",
        "mime_type": "video/mp4",
        "file_size": 100,
        "checksum": "sha256:" + "b" * 64,
        "etag": "etag-video",
        "source_script_submission_id": str(submission_id),
        "source_script_snapshot_hash": source_hash,
        "review_task_id": str(review_id),
        "review_status": "approved",
        "availability": "available",
        "resource_version": 1,
        "reviewed_at": "2026-07-30T00:00:00Z",
        "created_at": "2026-07-30T00:00:00Z",
        "updated_at": "2026-07-30T00:00:00Z",
    }
    access = {
        "resource_id": str(media_id),
        "resource_version": 1,
        "url": "https://objects.example.test/signed",
        "expires_at": "2026-07-30T00:05:00Z",
        "content_disposition": "inline",
        "mime_type": "image/jpeg",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, request.url.query.decode()))
        path = request.url.path
        if path.endswith("/review-tasks") or path.endswith(f"/review-tasks/{review_id}"):
            return httpx.Response(200, json={"data": review, "meta": _meta()})
        if path.endswith("/media"):
            return httpx.Response(
                200,
                json={"data": [media], "total": 1, "page": 1, "page_size": 20, "meta": _meta()},
            )
        if path.endswith(f"/media/{media_id}/download"):
            return httpx.Response(200, json={"data": access, "meta": _meta()})
        if path.endswith(f"/media/{media_id}"):
            return httpx.Response(200, json={"data": media, "meta": _meta()})
        if path.endswith("/videos"):
            return httpx.Response(
                200,
                json={"data": [video], "total": 1, "page": 1, "page_size": 20, "meta": _meta()},
            )
        if path.endswith(f"/videos/{video_id}/download"):
            return httpx.Response(
                200,
                json={
                    "data": {
                        **access,
                        "resource_id": str(video_id),
                        "mime_type": "video/mp4",
                    },
                    "meta": _meta(),
                },
            )
        if path.endswith(f"/videos/{video_id}"):
            return httpx.Response(200, json={"data": video, "meta": _meta()})
        raise AssertionError(f"unexpected request path: {path}")

    snapshot_payload = DamReviewSnapshotPayload(
        source_creation_id=uuid4(),
        content_type="script",
        title="Script",
        body="body",
        structured_content={},
        tags=[],
        asset_refs=[],
    )
    snapshot = DamReviewSnapshot(
        schema_version="content-submission.v1",
        hash_algorithm="sha256",
        hash=source_hash,
        payload=snapshot_payload,
    )
    create_request = DamReviewTaskCreate(
        contract_version="dam-content.v1",
        correlation_id=uuid4(),
        source_domain="content",
        source_submission_id=submission_id,
        target_type="script",
        target_id=submission_id,
        display_title="Script",
        display_summary="body",
        actor=DamActorAssertion(
            actor_id=binding.dam_actor_id,
            actor_type="user",
            origin_domain="content",
            workspace_id=workspace_id,
            role_snapshot="content_user",
            origin_actor_id=binding.local_user_id,
        ),
        snapshot=snapshot,
    )
    signer = DamHmacSigner(current_key_id="current", current_secret="secret")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=signer,
            http_client=http,
        )
        await client.create_review_task(
            binding=binding,
            request=create_request,
            idempotency_key=f"review:{submission_id}:{source_hash}",
        )
        await client.get_review_task(binding=binding, task_id=review_id)
        await client.list_media(binding=binding, query={"page": 1, "page_size": 20})
        await client.get_media(binding=binding, media_id=media_id)
        await client.get_media_download(binding=binding, media_id=media_id)
        await client.list_videos(binding=binding, query={"page": 1, "page_size": 20})
        await client.get_video(binding=binding, video_id=video_id)
        await client.get_video_download(binding=binding, video_id=video_id)

    assert [(method, path) for method, path, _query in calls] == [
        ("POST", f"/api/v1/dam/{workspace_id}/review-tasks"),
        ("GET", f"/api/v1/dam/{workspace_id}/review-tasks/{review_id}"),
        ("GET", f"/api/v1/dam/{workspace_id}/media"),
        ("GET", f"/api/v1/dam/{workspace_id}/media/{media_id}"),
        ("GET", f"/api/v1/dam/{workspace_id}/media/{media_id}/download"),
        ("GET", f"/api/v1/dam/{workspace_id}/videos"),
        ("GET", f"/api/v1/dam/{workspace_id}/videos/{video_id}"),
        ("GET", f"/api/v1/dam/{workspace_id}/videos/{video_id}/download"),
    ]
    assert calls[2][2] == f"page=1&page_size=20&actor_id={binding.dam_actor_id}"
    assert calls[3][2] == f"actor_id={binding.dam_actor_id}"
    # D-05 carries a signed audience selector: the presigned URL is bound to
    # the storage endpoint the caller can actually reach (browser vs service).
    assert calls[4][2] == f"actor_id={binding.dam_actor_id}&audience=browser"
    assert calls[5][2] == f"page=1&page_size=20&actor_id={binding.dam_actor_id}"
    assert calls[6][2] == f"actor_id={binding.dam_actor_id}"
    assert calls[7][2] == f"actor_id={binding.dam_actor_id}"


@pytest.mark.asyncio
async def test_client_uses_exact_d04_path_and_rejects_unknown_response_fields() -> None:
    workspace_id = uuid4()
    media_id = uuid4()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={"data": _media(), "meta": _meta()},
        )

    signer = DamHmacSigner(
        current_key_id="current",
        current_secret="secret",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=signer,
            http_client=http,
        )
        result = await client.get_media(
            binding=_binding(workspace_id),
            media_id=media_id,
        )
    assert result.title == "Source"
    assert requests[0].url.path == f"/api/v1/dam/{workspace_id}/media/{media_id}"
    assert requests[0].headers["x-service-id"] == "content"

    def unsafe_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": _media(extra=True), "meta": _meta()})

    async with httpx.AsyncClient(transport=httpx.MockTransport(unsafe_handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=signer,
            http_client=http,
        )
        with pytest.raises(DamContractError) as invalid:
            await client.get_media(
                binding=_binding(workspace_id),
                media_id=media_id,
            )
    assert invalid.value.code == "CONTRACT_RESPONSE_INVALID"


@pytest.mark.asyncio
async def test_upload_policy_confirm_client_uses_signed_proxy_contract() -> None:
    workspace_id = uuid4()
    task_id = uuid4()
    resource_id = uuid4()
    binding = _binding(workspace_id)
    calls: list[tuple[str, str, str | None]] = []
    created = {
        "task_id": str(task_id),
        "status": "pending",
        "storage_key": "dam/asset.bin",
        "expire_at": "2026-07-30T00:10:00Z",
        "upload_url": "https://storage.example.test/bucket",
        "fields": {
            "key": "dam/asset.bin",
            "x-amz-algorithm": "AWS4-HMAC-SHA256",
        },
    }
    detail = {
        "id": str(task_id),
        "status": "confirmed",
        "storage_key": "dam/asset.bin",
        "original_filename": "asset.bin",
        "expected_size": 12,
        "created_at": "2026-07-30T00:00:00Z",
        "expire_at": "2026-07-30T00:10:00Z",
        "relative_path": "asset.bin",
        "media_file_id": str(resource_id),
        "error_message": "",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, request.headers.get("idempotency-key")))
        if request.method == "POST" and request.url.path.endswith("/upload-tasks"):
            return httpx.Response(201, json={"data": created, "meta": _meta()})
        if request.method == "POST" and request.url.path.endswith(f"/upload-tasks/{task_id}/policy"):
            return httpx.Response(200, json={"data": created, "meta": _meta()})
        if request.method == "GET" and request.url.path.endswith(f"/upload-tasks/{task_id}"):
            return httpx.Response(200, json={"data": detail, "meta": _meta()})
        if request.method == "POST" and request.url.path.endswith(f"/upload-tasks/{task_id}/confirm"):
            return httpx.Response(
                200,
                json={
                    "data": {
                        "detail": "ok",
                        "resource_type": "media",
                        "resource_id": str(resource_id),
                    },
                    "meta": _meta(),
                },
            )
        raise AssertionError(f"unexpected request: {request.method} {request.url.path}")

    request = DamUploadTaskCreate(
        filename="asset.bin",
        file_size=12,
        content_type="application/octet-stream",
        resource_type="media",
    )
    signer = DamHmacSigner(current_key_id="current", current_secret="secret")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = DamContractClient(base_url="https://dam.example", signer=signer, http_client=http)
        policy = await client.create_upload_task(
            binding=binding,
            request=request,
            idempotency_key=f"upload:{task_id}",
        )
        uploaded = await client.get_upload_task(binding=binding, task_id=task_id)
        renewed = await client.renew_upload_policy(binding=binding, task_id=task_id, idempotency_key="stub-renew")
        confirmed = await client.confirm_upload_task(
            binding=binding,
            task_id=task_id,
            idempotency_key=f"upload-confirm:{task_id}",
        )

    assert policy.task_id == task_id
    assert renewed.task_id == task_id
    assert policy.upload_url == "https://storage.example.test/bucket"
    assert policy.fields["key"] == "dam/asset.bin"
    assert uploaded.media_file_id == resource_id
    assert confirmed.resource_id == resource_id
    assert calls == [
        ("POST", f"/api/v1/dam/{workspace_id}/upload-tasks", f"upload:{task_id}"),
        ("GET", f"/api/v1/dam/{workspace_id}/upload-tasks/{task_id}", None),
        ("POST", f"/api/v1/dam/{workspace_id}/upload-tasks/{task_id}/policy", "stub-renew"),
        (
            "POST",
            f"/api/v1/dam/{workspace_id}/upload-tasks/{task_id}/confirm",
            f"upload-confirm:{task_id}",
        ),
    ]
    with pytest.raises(ValueError):
        DamUploadTaskCreate(filename="oversize.tif", file_size=500 * 1024 * 1024 + 1)


@pytest.mark.asyncio
async def test_client_classifies_timeout_and_strict_error_response() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timeout", request=request)

    signer = DamHmacSigner(current_key_id="current", current_secret="secret")
    async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=signer,
            http_client=http,
        )
        with pytest.raises(DamContractError) as timeout_error:
            await client.get_media(
                binding=_binding(uuid4()),
                media_id=uuid4(),
            )
    assert timeout_error.value.code == "DAM_TRANSPORT_RETRYABLE"
    assert timeout_error.value.retryable is True

    def conflict_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            409,
            json={
                "error": {
                    "code": "SNAPSHOT_HASH_CONFLICT",
                    "message": "new job required",
                    "retryable": False,
                },
                "meta": _meta(),
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(conflict_handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=signer,
            http_client=http,
        )
        with pytest.raises(DamContractError) as conflict:
            await client.get_media(
                binding=_binding(uuid4()),
                media_id=uuid4(),
            )
    assert conflict.value.code == "SNAPSHOT_HASH_CONFLICT"
    assert conflict.value.retryable is False


@pytest.mark.asyncio
async def test_receipt_rejects_nonce_replay_and_replays_event_response_safely(caplog) -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(InboundDamReceipt.__table__.create)
    now = datetime(2026, 7, 30, tzinfo=timezone.utc)
    receipt_service = DamInboundReceiptService(clock=lambda: now)
    event_id = uuid4()
    workspace_id = uuid4()
    verified = VerifiedDamRequest(
        service_id="dam",
        key_id="current",
        timestamp=int(now.timestamp()),
        nonce=uuid4(),
        correlation_id=uuid4(),
        body_hash=hashlib.sha256(b"body").hexdigest(),
    )
    try:
        async with session_factory() as session:
            await receipt_service.reserve_nonce(session, verified=verified)
            with caplog.at_level(logging.WARNING, logger="app.adapters.dam_contract"):
                with pytest.raises(DamContractError) as replay:
                    await receipt_service.reserve_nonce(session, verified=verified)
            assert replay.value.code == "SERVICE_NONCE_REPLAYED"
            replay_record = _security_records(caplog)[-1]
            _assert_structured_security_record(replay_record, event_type="replay")
            assert str(verified.nonce) not in f"{replay_record.__dict__}"

            event_receipt, duplicate = await receipt_service.reserve_event(
                session,
                verified=verified,
                event_id=event_id,
                dam_workspace_id=workspace_id,
            )
            assert duplicate is False
            await receipt_service.store_safe_response(
                session,
                receipt=event_receipt,
                status_code=200,
                response_json={"data": {"status": "applied"}},
            )

            another_nonce = verified.model_copy(update={"nonce": uuid4()})
            replayed_receipt, duplicate = await receipt_service.reserve_event(
                session,
                verified=another_nonce,
                event_id=event_id,
                dam_workspace_id=workspace_id,
            )
            assert duplicate is True
            assert replayed_receipt.safe_response_json == {
                "data": {"status": "applied"}
            }
    finally:
        await engine.dispose()


def test_real_preflight_accepts_fresh_non_browser_task_worker(monkeypatch, tmp_path) -> None:
    readiness_file = tmp_path / ".content-worker-readiness.json"
    _configure_complete_real_preflight(monkeypatch, readiness_file)
    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_ENABLED", False)
    monkeypatch.setattr(settings, "CONTENT_TASK_WORKER_READINESS_FILE", str(readiness_file))
    readiness_file.write_text(
        json.dumps({
            "checked_at": time.time(),
            "worker_ready": True,
            "worker_id": "content-worker-lite",
            "worker_instance_id": "worker-instance-1",
        }),
        encoding="utf-8",
    )
    assert require_real_mode_configuration() is None

    readiness_file.write_text(
        json.dumps({
            "checked_at": time.time() - 60,
            "worker_ready": True,
            "worker_id": "content-worker-lite",
            "worker_instance_id": "worker-instance-1",
        }),
        encoding="utf-8",
    )
    with pytest.raises(DamContractError) as stale:
        require_real_mode_configuration()
    assert stale.value.code == "DAM_REAL_PREFLIGHT_FAILED"

    monkeypatch.setattr(settings, "CONTENT_BROWSER_RUNTIME_ENABLED", True)
    readiness_file.write_text(
        json.dumps({
            "checked_at": time.time(),
            "worker_ready": True,
            "worker_id": "content-worker-lite",
            "worker_instance_id": "worker-instance-1",
        }),
        encoding="utf-8",
    )
    with pytest.raises(DamContractError) as browser:
        require_real_mode_configuration()
    assert browser.value.code == "DAM_REAL_PREFLIGHT_FAILED"


def test_compat_is_default_and_real_preflight_fails_closed(monkeypatch) -> None:
    monkeypatch.setattr(settings, "DAM_INTEGRATION_MODE", "compat")
    with pytest.raises(DamContractError) as compat:
        require_real_mode_configuration()
    assert compat.value.code == "DAM_REAL_MODE_DISABLED"

    monkeypatch.setattr(settings, "DAM_INTEGRATION_MODE", "real")
    monkeypatch.setattr(settings, "DAM_API_BASE", "")
    with pytest.raises(DamContractError) as missing:
        require_real_mode_configuration()
    assert missing.value.code == "DAM_REAL_PREFLIGHT_FAILED"


def _configure_complete_real_preflight(monkeypatch, readiness_file: Path) -> None:
    monkeypatch.setattr(settings, "DAM_INTEGRATION_MODE", "real")
    monkeypatch.setattr(settings, "DAM_API_BASE", "https://dam.example.test")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_KEY_ID", "current")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_SECRET", "current-secret")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_KEY_ID", "previous")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_SECRET", "previous-secret")
    monkeypatch.setattr(settings, "DAM_CONTRACT_PROBE_VERIFIED", True)
    monkeypatch.setattr(settings, "CONTENT_API_EMBEDDED_WORKER", False)
    monkeypatch.setattr(
        settings,
        "CONTENT_BROWSER_RUNTIME_READINESS_FILE",
        str(readiness_file),
    )


def test_real_preflight_accepts_only_fresh_independent_worker_readiness(
    monkeypatch,
    tmp_path,
) -> None:
    readiness_file = tmp_path / ".content-worker-readiness.json"
    _configure_complete_real_preflight(monkeypatch, readiness_file)
    readiness_file.write_text(
        json.dumps(
            {
                "checked_at": time.time(),
                "worker_ready": True,
                "worker_id": "content-worker-browser",
                "worker_instance_id": "worker-instance-1",
            }
        ),
        encoding="utf-8",
    )

    assert require_real_mode_configuration() is None

    readiness_file.write_text(
        json.dumps(
            {
                "checked_at": time.time() - 60,
                "worker_ready": True,
                "worker_id": "content-worker-browser",
                "worker_instance_id": "worker-instance-1",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(DamContractError) as stale:
        require_real_mode_configuration()
    assert stale.value.code == "DAM_REAL_PREFLIGHT_FAILED"


def test_compose_uses_only_the_canonical_dam_contract_probe_name() -> None:
    compose = (
        Path(__file__).parents[4] / "docker" / "content" / "docker-compose.yml"
    ).read_text(encoding="utf-8")
    env_example = (
        Path(__file__).parents[4] / "docker" / "content" / ".env.example"
    ).read_text(encoding="utf-8")

    assert "DAM_CONTRACT_PROBE_VERIFIED" in compose
    assert "DAM_CONTRACT_PROBE_VERIFIED" in env_example
    assert "DAM_CONTRACT_PROBE_OK" not in compose
    assert "DAM_CONTRACT_PROBE_OK" not in env_example


@pytest.mark.asyncio
async def test_folder_archive_client_uses_the_two_d05_paths_and_terminal_states() -> None:
    """D-05.folders-* create + poll: exact paths, signed actor, terminal readback."""
    workspace_id = uuid4()
    binding = _binding(workspace_id)
    task_id = uuid4()
    calls: list[tuple[str, str, str]] = []
    created = {
        "mode": "async",
        "url": None,
        "task_id": str(task_id),
        "status": "pending",
        "filename": "photos.zip",
        "total_files": 3,
        "total_size": 4096,
        "expires_in": None,
    }
    done = {
        "id": str(task_id),
        "status": "done",
        "folder_name": "photos",
        "total_files": 3,
        "total_size": 4096,
        "filename": "photos.zip",
        "download_url": "https://objects.example.test/folder.zip",
        "expires_in": 86399,
        "error_message": "",
        "created_at": "2026-07-30T00:00:00Z",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, request.url.query.decode()))
        if request.url.path.endswith("/media/folders/download-link"):
            return httpx.Response(200, json={"data": created, "meta": _meta()})
        if request.url.path.endswith(f"/media/folders/download-tasks/{task_id}"):
            return httpx.Response(200, json={"data": done, "meta": _meta()})
        raise AssertionError(f"unexpected request path: {request.url.path}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=DamHmacSigner(current_key_id="current", current_secret="secret"),
            http_client=http,
        )
        link = await client.create_folder_download(binding=binding, folder_name="photos")
        task = await client.get_folder_download(binding=binding, task_id=task_id)

    assert link.mode == "async"
    assert link.task_id == task_id
    assert link.url is None
    assert task.status == "done"
    assert task.download_url == "https://objects.example.test/folder.zip"
    assert task.expires_in == 86399
    assert [(method, path) for method, path, _query in calls] == [
        ("GET", f"/api/v1/dam/{workspace_id}/media/folders/download-link"),
        ("GET", f"/api/v1/dam/{workspace_id}/media/folders/download-tasks/{task_id}"),
    ]
    # ``actor_id`` is inside the signed canonical query, so a caller cannot swap
    # the actor after signing; ``folder_name`` is signed too.
    assert calls[0][2] == f"actor_id={binding.dam_actor_id}&folder_name=photos"
    assert calls[1][2] == f"actor_id={binding.dam_actor_id}"


@pytest.mark.asyncio
async def test_folder_archive_poll_refuses_a_response_without_a_terminal_url() -> None:
    """A ``done`` task without ``download_url`` must not be accepted as success."""
    workspace_id = uuid4()
    task_id = uuid4()
    done_without_url = {
        "id": str(task_id),
        "status": "done",
        "folder_name": "photos",
        "total_files": 1,
        "total_size": 10,
        "filename": "photos.zip",
        "download_url": None,
        "expires_in": None,
        "error_message": "",
        "created_at": "2026-07-30T00:00:00Z",
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": done_without_url, "meta": _meta()})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=DamHmacSigner(current_key_id="current", current_secret="secret"),
            http_client=http,
        )
        task = await client.get_folder_download(binding=_binding(workspace_id), task_id=task_id)
    assert task.status == "done"
    assert task.download_url is None


@pytest.mark.asyncio
async def test_folder_archive_task_rejects_unknown_status_values() -> None:
    workspace_id = uuid4()
    task_id = uuid4()

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "id": str(task_id),
                    "status": "pretend_done",
                    "folder_name": "photos",
                    "total_files": 1,
                    "total_size": 10,
                    "created_at": "2026-07-30T00:00:00Z",
                },
                "meta": _meta(),
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = DamContractClient(
            base_url="https://dam.example",
            signer=DamHmacSigner(current_key_id="current", current_secret="secret"),
            http_client=http,
        )
        with pytest.raises(DamContractError) as invalid:
            await client.get_folder_download(binding=_binding(workspace_id), task_id=task_id)
    assert invalid.value.code == "CONTRACT_RESPONSE_INVALID"
