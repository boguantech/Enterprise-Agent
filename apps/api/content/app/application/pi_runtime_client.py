from __future__ import annotations

import json
import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.config import settings
from app.mcp_security import issue_delegation
from app.observability import trace_span


async def stream_pi_turn(
    *,
    messages: list[dict[str, Any]],
    actor_id: uuid.UUID,
    workspace_id: uuid.UUID,
    thread_id: uuid.UUID,
    traceparent: str | None = None,
    config_id: str | None = None,
    model_override: str | None = None,
    signal: Any = None,
) -> AsyncIterator[dict[str, Any]]:
    """Proxy one stateless PI turn; no thread/checkpoint state lives in Node."""
    delegation = issue_delegation(actor_id=actor_id, workspace_id=workspace_id, thread_id=thread_id)
    headers = {"content-type": "application/json", "authorization": f"Bearer {delegation}"}
    if traceparent:
        headers["traceparent"] = traceparent
    payload = {
        "requestId": str(uuid.uuid4()),
        "messages": messages,
        "delegation": delegation,
        "traceparent": traceparent,
        "config_id": config_id,
        "model_override": model_override,
    }
    timeout = httpx.Timeout(settings.PI_RUNTIME_TIMEOUT_SECONDS, connect=10.0)
    async with trace_span(traceparent, "pi.turn", component="python-proxy"):
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{settings.PI_RUNTIME_URL.rstrip('/')}/internal/turn/stream", headers=headers, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if signal is not None and getattr(signal, "is_set", lambda: False)():
                        # Closing the response actively propagates cancellation to
                        # Node's AbortSignal instead of allowing a disconnected
                        # browser to finish a tool loop or emit a final write.
                        await response.aclose()
                        raise asyncio.CancelledError()
                    if not line.strip():
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(event, dict):
                        yield event
