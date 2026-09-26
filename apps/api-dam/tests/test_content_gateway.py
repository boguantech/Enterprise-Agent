import json
import uuid
from datetime import datetime, timezone

import httpx
import pytest

from integrations.content_gateway import (
    ContentGateway,
    ContentGatewayError,
    ContentScriptProjection,
    DeliveryOutcome,
)


def _script_payload(workspace_id: uuid.UUID, *, extra: dict | None = None) -> dict:
    payload = {
        "publishing_job_id": str(uuid.uuid4()),
        "workspace_id": str(workspace_id),
        "creation_id": str(uuid.uuid4()),
        "content_type": "script",
        "title": "已确认脚本",
        "approval_status": "confirmed",
        "snapshot_hash": "a" * 64,
        "confirmed_at": "2026-09-06T12:00:00Z",
        "source_availability": "available",
        "updated_at": "2026-09-06T12:00:00Z",
    }
    if extra:
        payload.update(extra)
    return payload


@pytest.mark.asyncio
async def test_c03_gateway_uses_injected_transport_clock_nonce_and_strict_projection():
    workspace_id = uuid.uuid4()
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "data": [_script_payload(workspace_id)],
                "total": 1,
                "page": 1,
                "page_size": 20,
                "meta": {
                    "request_id": str(uuid.uuid4()),
                    "correlation_id": str(uuid.uuid4()),
                    "contract_version": "dam-content.v1",
                },
            },
        )

    fixed_nonce = uuid.UUID("00000000-0000-4000-8000-000000000003")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        gateway = ContentGateway(
            http_client=client,
            clock=lambda: 1_785_227_400,
            nonce_factory=lambda: fixed_nonce,
            correlation_factory=lambda: uuid.UUID("00000000-0000-4000-8000-000000000004"),
        )
        result = await gateway.get_published_scripts(workspace_id, page=1, page_size=20)

    assert len(result.data) == 1
    assert isinstance(result.data[0], ContentScriptProjection)
    assert result.data[0].workspace_id == workspace_id
    assert requests[0].url.path == "/api/v1/publish/jobs"
    assert requests[0].headers["x-timestamp"] == "1785227400"
    assert requests[0].headers["x-nonce"] == str(fixed_nonce)


@pytest.mark.asyncio
async def test_c04_gateway_rejects_private_or_cross_workspace_projection():
    workspace_id = uuid.uuid4()

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=json.dumps(
                {
                    "data": _script_payload(workspace_id, extra={"remote_id": "must-not-cross"}),
                    "meta": {
                        "request_id": str(uuid.uuid4()),
                        "correlation_id": str(uuid.uuid4()),
                        "contract_version": "dam-content.v1",
                    },
                }
            ).encode(),
            headers={"content-type": "application/json"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        gateway = ContentGateway(http_client=client)
        with pytest.raises(ContentGatewayError, match="contract invalid"):
            await gateway.get_script_detail(workspace_id, uuid.uuid4())


@pytest.mark.asyncio
async def test_c04_gateway_fails_closed_on_workspace_mismatch():
    workspace_id = uuid.uuid4()
    other_workspace_id = uuid.uuid4()

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": _script_payload(other_workspace_id),
                "meta": {
                    "request_id": str(uuid.uuid4()),
                    "correlation_id": str(uuid.uuid4()),
                    "contract_version": "dam-content.v1",
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        gateway = ContentGateway(http_client=client)
        with pytest.raises(ContentGatewayError, match="Workspace mismatch"):
            await gateway.get_script_detail(workspace_id, uuid.uuid4())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "retryable", "error_code"),
    [
        (429, True, "CONTENT_HTTP_429"),
        (503, True, "CONTENT_HTTP_5XX"),
        (400, False, "CONTENT_HTTP_4XX"),
    ],
)
async def test_outbox_delivery_classifies_content_http_failures(status_code, retryable, error_code):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code)

    event_id = uuid.uuid4()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        gateway = ContentGateway(http_client=client)
        result = await gateway.deliver_event(
            "review.callback", {"event_id": str(event_id), "contract_version": "dam-content.v1"}
        )

    assert result == DeliveryOutcome(False, retryable=retryable, error_code=error_code)
