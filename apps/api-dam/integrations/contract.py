"""Shared DAM contract helpers.

The module deliberately contains protocol-only primitives.  Domain routers
must not reimplement canonical JSON, query encoding or response envelopes.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import uuid
from datetime import datetime, timezone
from urllib.parse import quote
from typing import Any, Mapping, Sequence

import rfc8785


CONTRACT_VERSION = "dam-content.v1"
logger = logging.getLogger(__name__)


def redact_log_value(value: Any, *, length: int = 16) -> str:
    """Return a deterministic non-reversible token for sensitive log values."""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:length]


def log_dam_security_event(
    *,
    event_type: str,
    operation: str,
    result: str,
    workspace_id: uuid.UUID | None = None,
    workspace_hash: str | None = None,
    latency_ms: int = 0,
    retry_classification: str = "none",
    level: int = logging.WARNING,
) -> None:
    """Emit a minimal allowlisted event without raw tenant or secret values."""
    safe_workspace = (
        redact_log_value(workspace_id)
        if workspace_id is not None
        else redact_log_value(workspace_hash or "unknown")
    )
    safe_retry = retry_classification if retry_classification in {"none", "retryable", "terminal"} else "terminal"
    logger.log(
        level,
        "dam_security_event",
        extra={
            "event_type": str(event_type)[:80],
            "operation": str(operation)[:80],
            "contract_version": CONTRACT_VERSION,
            "workspace_hash": safe_workspace,
            "result": str(result)[:80],
            "latency_ms": max(0, int(latency_ms)),
            "retry_classification": safe_retry,
        },
    )


def canonical_query(items: Mapping[str, Any] | Sequence[tuple[str, Any]] | None) -> str:
    if not items:
        return ""
    raw = items.items() if isinstance(items, Mapping) else items
    pairs: list[tuple[str, str]] = []
    for key, value in raw:
        values = value if isinstance(value, (list, tuple)) else [value]
        for item in values:
            pairs.append((str(key), "" if item is None else str(item)))
    pairs.sort()
    return "&".join(
        f"{quote(key, safe='-._~')}={quote(value, safe='-._~')}"
        for key, value in pairs
    )


def canonical_json_bytes(value: Any) -> bytes:
    return rfc8785.dumps(value)


def body_hash(value: Any | None) -> str:
    raw = b"" if value is None else canonical_json_bytes(value)
    return hashlib.sha256(raw).hexdigest()


def signing_string(*, method: str, path: str, query: str, body_sha256: str, timestamp: int, nonce: str) -> str:
    return "\n".join([method.upper(), path, query, body_sha256, str(timestamp), nonce])


def sign_request(*, secret: str, service_id: str, key_id: str, method: str, path: str,
                 query: Mapping[str, Any] | Sequence[tuple[str, Any]] | None,
                 body: Any | None, timestamp: int, nonce: str, correlation_id: str) -> dict[str, str]:
    digest = body_hash(body)
    raw = signing_string(
        method=method,
        path=path,
        query=canonical_query(query),
        body_sha256=digest,
        timestamp=timestamp,
        nonce=nonce,
    )
    signature = hmac.new(secret.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "X-Service-Id": service_id,
        "X-Key-Id": key_id,
        "X-Timestamp": str(timestamp),
        "X-Nonce": nonce,
        "X-Content-Signature": f"v1={signature}",
        "X-Correlation-Id": correlation_id,
        "Content-Type": "application/json; charset=utf-8",
    }


def contract_meta(request_id: str | uuid.UUID | None = None,
                  correlation_id: str | uuid.UUID | None = None) -> dict[str, str]:
    return {
        "request_id": str(request_id or uuid.uuid4()),
        "correlation_id": str(correlation_id or uuid.uuid4()),
        "contract_version": CONTRACT_VERSION,
    }


def contract_ok(data: Any, *, request_id: str | uuid.UUID | None = None,
                correlation_id: str | uuid.UUID | None = None) -> dict[str, Any]:
    return {"data": data, "meta": contract_meta(request_id, correlation_id)}


def contract_page(data: list[Any], total: int, page: int, page_size: int, *,
                  request_id: str | uuid.UUID | None = None,
                  correlation_id: str | uuid.UUID | None = None) -> dict[str, Any]:
    return {
        "data": data,
        "total": total,
        "page": page,
        "page_size": page_size,
        "meta": contract_meta(request_id, correlation_id),
    }


def fixed_contract_vector() -> dict[str, str]:
    """The 22号合同 deterministic HMAC vector, for contract tests only."""
    body = {
        "contract_version": CONTRACT_VERSION,
        "event_id": "00000000-0000-4000-8000-000000000001",
        "workspace_id": "00000000-0000-4000-8000-000000000002",
    }
    timestamp = 1785227400
    nonce = "00000000-0000-4000-8000-000000000003"
    raw = signing_string(
        method="POST",
        path="/api/v1/publish/callback",
        query="",
        body_sha256=body_hash(body),
        timestamp=timestamp,
        nonce=nonce,
    )
    signature = hmac.new(
        b"dam-content-contract-test-secret-v1", raw.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {"body_sha256": body_hash(body), "signature": f"v1={signature}"}
