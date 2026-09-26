"""``X-Service-Id`` must never authenticate a caller on its own.

``_verify_content_hmac`` used to open with::

    if getattr(request.state, "service_id", None) == "content":
        return "content"

before the required-header check. Nothing in this application ever writes
``request.state.service_id`` except line ~250 of the same function, *after* the
guard, so the branch was unreachable — a live probe confirmed a forged
signature with ``X-Service-Id: content`` still answered 401
``SERVICE_KEY_EXPIRED``. But it is a latent total bypass: the first piece of
middleware that sets that attribute for any reason turns it into one, and the
HMAC, the timestamp window and the nonce/receipt write would all be skipped.

The tests below drive the dependency directly, which lets them assert the
signature check specifically rather than whatever error the route would raise
first.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from dependencies import service_auth
from integrations.contract import canonical_query, signing_string


class _Result:
    def __init__(self, value=None):
        self._value = value

    def scalar_one_or_none(self):
        return self._value

    def scalars(self):
        return self

    def first(self):
        return self._value


class _DB:
    """Minimal AsyncSession stand-in: no receipt ever exists yet."""

    async def execute(self, _statement):
        return _Result(None)

    def add(self, _obj):
        return None

    async def flush(self):
        return None


def _request(headers: dict[str, str], *, path: str = "/api/v1/dam/ws/media") -> Request:
    async def _receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        "query_string": b"",
        "client": ("172.18.0.4", 12345),
    }
    request = Request(scope, receive=_receive)
    request.scope["path_params"] = {}
    return request


KEY_ID = "dam-test-key"
SECRET = "dam-test-secret"


def _signed_headers(nonce: uuid.UUID) -> dict[str, str]:
    timestamp = int(time.time())
    raw = signing_string(
        method="GET",
        path="/api/v1/dam/ws/media",
        query=canonical_query([]),
        body_sha256=hashlib.sha256(b"").hexdigest(),
        timestamp=timestamp,
        nonce=str(nonce),
    )
    signature = "v1=" + hmac.new(SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return {
        "X-Service-Id": "content",
        "X-Key-ID": KEY_ID,
        "X-Timestamp": str(timestamp),
        "X-Nonce": str(nonce),
        "X-Correlation-ID": str(uuid.uuid4()),
        "X-Content-Signature": signature,
    }


@pytest.mark.asyncio
async def test_forged_signature_cannot_authenticate_by_declaring_itself_content():
    """The exact bypass: claim the service id, sign nothing, send junk."""
    nonce = uuid.uuid4()
    request = _request(
        {
            "X-Service-Id": "content",
            "X-Key-ID": "bogus",
            "X-Timestamp": str(int(time.time())),
            "X-Nonce": str(nonce),
            "X-Correlation-ID": str(uuid.uuid4()),
            "X-Content-Signature": "v1=deadbeef",
        }
    )
    request.state.service_id = "content"  # simulate any middleware setting it
    with pytest.raises(HTTPException) as excinfo:
        await service_auth._verify_content_hmac(
            request, _DB(), key_pairs=[(KEY_ID, SECRET)]
        )
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "SERVICE_KEY_EXPIRED"


@pytest.mark.asyncio
async def test_service_id_alone_is_not_sufficient_without_any_headers():
    request = _request({})
    request.state.service_id = "content"
    with pytest.raises(HTTPException) as excinfo:
        await service_auth._verify_content_hmac(request, _DB(), key_pairs=[(KEY_ID, SECRET)])
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "SERVICE_SIGNATURE_REQUIRED"


@pytest.mark.asyncio
async def test_a_correctly_signed_request_still_authenticates():
    """Guard against over-correcting: the real contract must keep working."""
    request = _request(_signed_headers(uuid.uuid4()))
    service_id = await service_auth._verify_content_hmac(
        request, _DB(), key_pairs=[(KEY_ID, SECRET)]
    )
    assert service_id == "content"
    assert request.state.service_id == "content"
    assert request.state.nonce


@pytest.mark.asyncio
async def test_a_replayed_nonce_is_rejected():
    nonce = uuid.uuid4()
    headers = _signed_headers(nonce)

    class _ReplayDB(_DB):
        async def execute(self, _statement):
            return _Result(service_auth.RequestReceipt(service_id="content", nonce=nonce))

    with pytest.raises(HTTPException) as excinfo:
        await service_auth._verify_content_hmac(
            _request(headers), _ReplayDB(), key_pairs=[(KEY_ID, SECRET)]
        )
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "SERVICE_NONCE_REPLAY"
