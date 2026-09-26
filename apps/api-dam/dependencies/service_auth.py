"""Verification for Content -> DAM service requests."""
from __future__ import annotations

import json
import time
import uuid
import hmac
import hashlib
from collections.abc import Callable, Sequence
from typing import Annotated
from datetime import datetime, timedelta, timezone

import rfc8785
from fastapi import Depends, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from integrations.contract import canonical_query, signing_string
from models.request_receipt import RequestReceipt
from models.user import User, Workspace, WorkspaceMember

_ROLE_RANK = {
    "dam_pending": 0,
    "dam_downloader": 1,
    "dam_copywriter": 2,
    "dam_editor": 3,
    "dam_operator": 4,
    "dam_admin": 5,
}


def store_safe_response(request: Request, *, status_code: int, response: dict) -> None:
    """Attach a JSON-safe response to the existing request receipt."""
    receipt = getattr(request.state, "idempotency_receipt", None)
    if receipt is None:
        return
    receipt.response_status = status_code
    receipt.safe_response_json = jsonable_encoder(response)


async def authorize_signed_actor(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    min_role: str,
) -> WorkspaceMember:
    """Re-check the signed actor's current capability projection."""
    if min_role not in _ROLE_RANK:
        raise ValueError(f"unknown DAM role: {min_role}")
    actor = await db.get(User, actor_id)
    workspace = await db.get(Workspace, workspace_id)
    membership = (
        await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.user_id == actor_id,
                WorkspaceMember.workspace_id == workspace_id,
            )
        )
    ).scalar_one_or_none()
    if (
        actor is None
        or actor.status != "active"
        or workspace is None
        or workspace.status != "active"
        or membership is None
        or _ROLE_RANK.get(membership.dam_role, -1) < _ROLE_RANK[min_role]
    ):
        raise HTTPException(403, "ACTOR_NOT_AUTHORIZED")
    return membership


def _canonical_query(request: Request) -> str:
    return canonical_query(list(request.query_params.multi_items()))


async def _verify_content_hmac(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    *,
    clock: Callable[[], float] = time.time,
    key_pairs: Sequence[tuple[str, str]] | None = None,
) -> str:
    if getattr(request.state, "service_id", None) == "content":
        return "content"
    headers = {key.lower(): value for key, value in request.headers.items()}
    required = {
        "x-service-id",
        "x-key-id",
        "x-timestamp",
        "x-nonce",
        "x-content-signature",
        "x-correlation-id",
    }
    if not required.issubset(headers) or headers["x-service-id"] != "content":
        raise HTTPException(401, "SERVICE_SIGNATURE_REQUIRED")
    try:
        timestamp = int(headers["x-timestamp"])
        uuid.UUID(headers["x-nonce"])
        uuid.UUID(headers["x-correlation-id"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(401, "SERVICE_HEADERS_INVALID") from exc
    if abs(int(clock()) - timestamp) > 300:
        raise HTTPException(401, "SERVICE_TIMESTAMP_INVALID")

    key_id = headers["x-key-id"]
    resolved_key_pairs = key_pairs or [
        (settings.CONTENT_SERVICE_HMAC_CURRENT_KEY_ID, settings.CONTENT_SERVICE_HMAC_CURRENT_SECRET),
        (settings.CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID, settings.CONTENT_SERVICE_HMAC_PREVIOUS_SECRET),
    ]
    secret = next((value for key, value in resolved_key_pairs if key and key == key_id and value), None)
    if not secret:
        raise HTTPException(401, "SERVICE_KEY_EXPIRED")

    raw_body = await request.body()
    if len(raw_body) > settings.REQUEST_BODY_MAX_BYTES:
        raise HTTPException(413, "REQUEST_BODY_TOO_LARGE")
    if raw_body:
        try:
            body_hash = hashlib.sha256(rfc8785.dumps(json.loads(raw_body))).hexdigest()
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise HTTPException(422, "CONTRACT_BODY_INVALID") from exc
    else:
        body_hash = hashlib.sha256(b"").hexdigest()
    raw = signing_string(
        method=request.method,
        path=request.url.path,
        query=_canonical_query(request),
        body_sha256=body_hash,
        timestamp=timestamp,
        nonce=headers["x-nonce"],
    )
    expected = "v1=" + hmac.new(secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, headers["x-content-signature"]):
        raise HTTPException(401, "SERVICE_SIGNATURE_INVALID")
    actor_values = request.query_params.getlist("actor_id")
    parsed_body = json.loads(raw_body) if raw_body else {}
    if isinstance(parsed_body, dict):
        if parsed_body.get("actor_id") is not None:
            actor_values.append(parsed_body["actor_id"])
        nested = parsed_body.get("actor") or {}
        if isinstance(nested, dict) and nested.get("actor_id") is not None:
            actor_values.append(nested["actor_id"])
        workspace_id = request.path_params.get("workspace_id") or request.query_params.get("workspace_id")
        for value in (parsed_body.get("workspace_id"), nested.get("workspace_id") if isinstance(nested, dict) else None):
            if value is not None and workspace_id is not None and str(value) != str(workspace_id):
                raise HTTPException(403, "ACTOR_WORKSPACE_MISMATCH")
    try:
        actor_ids = {uuid.UUID(str(value)) for value in actor_values}
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "ACTOR_ID_INVALID") from exc
    if len(actor_ids) > 1:
        raise HTTPException(403, "ACTOR_BINDING_MISMATCH")
    if actor_ids:
        request.state.signed_actor_id = actor_ids.pop()
    # Persist the nonce before domain work.  A duplicate nonce is a replay,
    # and the dependency deliberately fails closed before any side effect.
    nonce = uuid.UUID(headers["x-nonce"])
    existing = (
        await db.execute(
            select(RequestReceipt).where(
                RequestReceipt.service_id == headers["x-service-id"],
                RequestReceipt.nonce == nonce,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(401, "SERVICE_NONCE_REPLAY")
    idempotency_key = headers.get("idempotency-key", "")
    if request.method.upper() != "GET" and not idempotency_key:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    if len(idempotency_key) > 160:
        raise HTTPException(422, "IDEMPOTENCY_KEY_INVALID")
    if idempotency_key:
        prior = (
            await db.execute(
                select(RequestReceipt).where(
                    RequestReceipt.service_id == headers["x-service-id"],
                    RequestReceipt.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if prior is not None:
            if prior.body_hash != body_hash:
                raise HTTPException(409, "IDEMPOTENCY_PAYLOAD_CONFLICT")
            if prior.safe_response_json is not None:
                request.state.replay_response = prior.safe_response_json
                request.state.replay_status = prior.response_status or 200
            else:
                # A committed receipt without a response belongs to an
                # in-flight/failed command.  Do not execute the domain work
                # a second time; the caller can retry after the original
                # transaction has settled.
                raise HTTPException(409, "IDEMPOTENCY_IN_PROGRESS")
            request.state.idempotency_receipt = prior
        else:
            prior = None
    else:
        prior = None
    # A replay with the same idempotency key must not create a second unique
    # receipt.  The domain handler may return its existing resource or the
    # saved safe response; either way no duplicate side effect is permitted.
    if prior is None:
        receipt = RequestReceipt(
            service_id=headers["x-service-id"],
            key_id=headers["x-key-id"],
            nonce=nonce,
            idempotency_key=idempotency_key or f"nonce:{headers['x-nonce']}",
            workspace_id=(
                uuid.UUID(str(request.path_params["workspace_id"]))
                if request.path_params.get("workspace_id")
                else None
            ),
            body_hash=body_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        try:
            if hasattr(db, "begin_nested"):
                async with db.begin_nested():
                    db.add(receipt)
                    await db.flush()
            else:
                db.add(receipt)
                await db.flush()
        except IntegrityError as exc:
            # Another request won the same nonce/idempotency race.  Resolve
            # the durable receipt and return the contract error instead of a
            # database 500; no domain handler has run yet.
            existing = (
                await db.execute(
                    select(RequestReceipt).where(
                        RequestReceipt.service_id == headers["x-service-id"],
                        (
                            (RequestReceipt.nonce == nonce)
                            | (RequestReceipt.idempotency_key == receipt.idempotency_key)
                        ),
                    )
                )
            ).scalars().first()
            if existing is not None and existing.nonce == nonce:
                raise HTTPException(401, "SERVICE_NONCE_REPLAY") from exc
            if existing is not None and existing.body_hash != body_hash:
                raise HTTPException(409, "IDEMPOTENCY_PAYLOAD_CONFLICT") from exc
            raise HTTPException(409, "IDEMPOTENCY_IN_PROGRESS") from exc
        request.state.idempotency_receipt = receipt
    request.state.service_id = headers["x-service-id"]
    request.state.key_id = headers["x-key-id"]
    request.state.nonce = headers["x-nonce"]
    request.state.correlation_id = headers["x-correlation-id"]
    request.state.contract_version = "dam-content.v1"
    return headers["x-service-id"]


async def verify_content_hmac(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> str:
    """FastAPI dependency using the production clock/key resolver."""
    return await _verify_content_hmac(request, db)


async def get_signed_actor(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    service_id: Annotated[str, Depends(verify_content_hmac)],
) -> User:
    """Resolve the domain principal from the actor covered by the HMAC."""
    actor_id = getattr(request.state, "signed_actor_id", None)
    if actor_id is None:
        raise HTTPException(403, "SIGNED_ACTOR_REQUIRED")
    actor = await db.get(User, actor_id)
    if actor is None or actor.status != "active":
        raise HTTPException(403, "ACTOR_NOT_AUTHORIZED")
    request.state.actor_id = actor.id
    return actor


async def verify_content_hmac_actor(
    workspace_id: uuid.UUID,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    service_id: Annotated[str, Depends(verify_content_hmac)],
    actor_id: Annotated[uuid.UUID, Query(...)],
) -> str:
    """Verify service HMAC and the signed actor's current DAM capability.

    ``actor_id`` is deliberately a required query parameter for read
    contracts. It is included in the canonical query by the Content client,
    so a caller cannot change the actor after signing.  The capability is
    looked up at execution time; disabled, missing, cross-workspace and
    pending actors fail closed without revealing resource existence.
    """
    resolved_actor_id = actor_id or getattr(request.state, "signed_actor_id", None)
    if resolved_actor_id is None:
        raise HTTPException(403, "SIGNED_ACTOR_REQUIRED")
    membership = await authorize_signed_actor(
        db, workspace_id=workspace_id, actor_id=resolved_actor_id, min_role="dam_downloader"
    )
    request.state.actor_id = resolved_actor_id
    request.state.actor_role = membership.dam_role
    request.state.actor_workspace_id = workspace_id
    return "content"


def require_content_hmac_actor(min_role: str):
    """FastAPI dependency factory for signed DAM read authorization."""
    if min_role not in _ROLE_RANK:
        raise ValueError(f"unknown DAM role: {min_role}")

    async def _dependency(
        workspace_id: uuid.UUID,
        request: Request,
        db: Annotated[AsyncSession, Depends(get_db)],
        service_id: Annotated[str, Depends(verify_content_hmac)],
        actor_id: Annotated[uuid.UUID, Query(...)],
    ) -> str:
        resolved_actor_id = actor_id
        signed_actor_id = getattr(request.state, "signed_actor_id", None)
        if signed_actor_id is not None and signed_actor_id != resolved_actor_id:
            raise HTTPException(403, "ACTOR_BINDING_MISMATCH")
        membership = await authorize_signed_actor(
            db, workspace_id=workspace_id, actor_id=resolved_actor_id, min_role=min_role
        )
        request.state.actor_id = resolved_actor_id
        request.state.actor_role = membership.dam_role
        request.state.actor_workspace_id = workspace_id
        return "content"

    return _dependency


def require_content_hmac_actor_body(min_role: str):
    """Write-command variant: actor may be carried in signed JSON body."""
    if min_role not in _ROLE_RANK:
        raise ValueError(f"unknown DAM role: {min_role}")

    async def _dependency(
        workspace_id: uuid.UUID,
        request: Request,
        db: Annotated[AsyncSession, Depends(get_db)],
        service_id: Annotated[str, Depends(verify_content_hmac)],
    ) -> str:
        resolved_actor_id = getattr(request.state, "signed_actor_id", None)
        if resolved_actor_id is None:
            raise HTTPException(403, "SIGNED_ACTOR_REQUIRED")
        membership = await authorize_signed_actor(
            db, workspace_id=workspace_id, actor_id=resolved_actor_id, min_role=min_role
        )
        request.state.actor_id = resolved_actor_id
        request.state.actor_role = membership.dam_role
        request.state.actor_workspace_id = workspace_id
        return service_id

    return _dependency


