from __future__ import annotations

import re
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import Any
from contextvars import ContextVar

import httpx


_TRACEPARENT_RE = re.compile(r"^00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}$", re.IGNORECASE)
current_traceparent: ContextVar[str | None] = ContextVar("content_traceparent", default=None)
logger = logging.getLogger("content.observability")

_SAFE_KEYS = {
    "trace_id", "span", "component", "operation", "tool_name", "risk_group",
    "status", "duration_ms", "model", "usage", "error_code", "object_ref",
}


def normalize_traceparent(value: str | None) -> str | None:
    text = str(value or "").strip().lower()
    return text if _TRACEPARENT_RE.fullmatch(text) else None


def trace_id_from_traceparent(value: str | None) -> str | None:
    normalized = normalize_traceparent(value)
    return normalized.split("-")[1] if normalized else None


def safe_trace_fields(value: str | None) -> dict[str, str]:
    trace_id = trace_id_from_traceparent(value)
    return {"trace_id": trace_id} if trace_id else {}


def safe_event_fields(traceparent: str | None, fields: dict[str, Any]) -> dict[str, Any]:
    """Build an allowlisted, credential-free trace event payload."""
    result: dict[str, Any] = {}
    result.update(safe_trace_fields(traceparent))
    for key, value in fields.items():
        if key not in _SAFE_KEYS:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            result[key] = value
        elif key == "usage" and isinstance(value, dict):
            result[key] = {k: value[k] for k in ("input_tokens", "output_tokens", "total_tokens") if k in value}
    return result


async def export_trace_event(
    traceparent: str | None,
    fields: dict[str, Any],
    *,
    endpoint: str | None,
) -> dict[str, Any]:
    """Emit a safe event locally and optionally to a configurable OTLP endpoint.

    An empty endpoint is a deliberate, stable no-op for local/dev deployments.
    The exporter never raises into a business request and never sends raw fields.
    """
    event = safe_event_fields(traceparent, fields)
    logger.info("assistant.trace %s", json.dumps(event, ensure_ascii=False, sort_keys=True))
    if not endpoint:
        return event
    attributes = [
        {"key": key, "value": {"stringValue": str(value)}}
        for key, value in event.items()
        if key != "trace_id"
    ]
    body = {
        "resourceSpans": [
            {
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "name": event.get("span", "assistant"),
                                "attributes": attributes,
                            }
                        ]
                    }
                ]
            }
        ]
    }
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(endpoint.rstrip("/") + "/v1/traces", json=body)
    except Exception:
        logger.debug("trace exporter unavailable", exc_info=True)
    return event


@asynccontextmanager
async def trace_span(
    traceparent: str | None,
    span: str,
    **fields: Any,
):
    """Emit allowlisted start/terminal events around an existing boundary."""
    from app.config import settings

    endpoint = settings.OTEL_EXPORTER_OTLP_ENDPOINT or None
    started = time.monotonic()
    await export_trace_event(
        traceparent,
        {"span": span, "status": "started", **fields},
        endpoint=endpoint,
    )
    try:
        yield
    except BaseException as exc:
        await export_trace_event(
            traceparent,
            {
                "span": span,
                "status": "error",
                "duration_ms": round((time.monotonic() - started) * 1000, 3),
                "error_code": exc.__class__.__name__,
                **fields,
            },
            endpoint=endpoint,
        )
        raise
    else:
        await export_trace_event(
            traceparent,
            {
                "span": span,
                "status": "ok",
                "duration_ms": round((time.monotonic() - started) * 1000, 3),
                **fields,
            },
            endpoint=endpoint,
        )
