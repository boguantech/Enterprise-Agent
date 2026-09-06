from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta, timezone
from typing import Any, TypeVar
from urllib.parse import quote

import httpx
import rfc8785
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.platform_account_runtime import (
    read_worker_runtime_readiness,
    worker_runtime_identity_ready,
)
from app.config import settings
from app.exceptions import AppError
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.schemas.dam_integration import (
    DamActorBinding,
    DamErrorResponse,
    DamFinishedVideoProjection,
    DamListResponse,
    DamMediaProjection,
    DamReviewTaskCreate,
    DamReviewTaskProjection,
    DamShortLivedAccess,
    DamSingleResponse,
    VerifiedDamRequest,
)


logger = logging.getLogger(__name__)
ResponseT = TypeVar("ResponseT", bound=BaseModel)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class DamContractError(AppError):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        *,
        retryable: bool = False,
        retry_after_seconds: int | None = None,
    ):
        super().__init__(code=code, message=message, status_code=status_code)
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


def dam_retry_delay_seconds(
    attempt: int,
    *,
    retry_after_seconds: int | None = None,
) -> int:
    if retry_after_seconds is not None:
        return max(1, min(retry_after_seconds, 1800))
    schedule = (5, 30, 120, 600, 1800)
    return schedule[min(max(attempt - 1, 0), len(schedule) - 1)]


def canonical_json_bytes(value: Any) -> bytes:
    try:
        return rfc8785.dumps(value)
    except (rfc8785.CanonicalizationError, TypeError, ValueError) as exc:
        raise DamContractError(
            "CONTRACT_BODY_INVALID",
            "Contract body cannot be canonicalized",
            422,
        ) from exc


def canonical_json_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def _workspace_hash(workspace_id: uuid.UUID) -> str:
    return hashlib.sha256(str(workspace_id).encode("ascii")).hexdigest()[:16]


def _safe_event_token(value: str, *, max_length: int = 80) -> str:
    normalized = "".join(
        character if character.isalnum() or character in "._-" else "_"
        for character in str(value)
    )
    return normalized[:max_length] or "unknown"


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
    """Emit one safe structured DAM event without raw cross-domain facts."""
    safe_workspace_hash = (
        _workspace_hash(workspace_id)
        if workspace_id is not None
        else _safe_event_token(workspace_hash or "unknown", max_length=32)
    )
    safe_retry = (
        retry_classification
        if retry_classification in {"none", "retryable", "terminal"}
        else "terminal"
    )
    logger.log(
        level,
        "dam_security_event",
        extra={
            "event_type": _safe_event_token(event_type),
            "operation": _safe_event_token(operation),
            "contract_version": "dam-content.v1",
            "workspace_hash": safe_workspace_hash,
            "result": _safe_event_token(result),
            "latency_ms": max(0, int(latency_ms)),
            "retry_classification": safe_retry,
        },
    )


def canonical_query(items: Mapping[str, Any] | Sequence[tuple[str, Any]] | None) -> str:
    if not items:
        return ""
    raw_items = items.items() if isinstance(items, Mapping) else items
    flattened: list[tuple[str, str]] = []
    for key, value in raw_items:
        values = value if isinstance(value, (list, tuple)) else [value]
        for item in values:
            flattened.append((str(key), "" if item is None else str(item)))
    flattened.sort(key=lambda item: (item[0], item[1]))
    return "&".join(
        f"{quote(key, safe='-._~')}={quote(value, safe='-._~')}"
        for key, value in flattened
    )


def signing_string(
    *,
    method: str,
    path: str,
    query: str,
    body_hash: str,
    timestamp: int,
    nonce: uuid.UUID | str,
) -> str:
    return "\n".join(
        [
            method.upper(),
            path,
            query,
            body_hash,
            str(timestamp),
            str(nonce),
        ]
    )


class DamHmacSigner:
    def __init__(
        self,
        *,
        current_key_id: str,
        current_secret: str,
        previous_key_id: str = "",
        previous_secret: str = "",
        expected_service_id: str = "dam",
        clock: Callable[[], float] = time.time,
        nonce_factory: Callable[[], uuid.UUID] = uuid.uuid4,
        correlation_factory: Callable[[], uuid.UUID] = uuid.uuid4,
        clock_skew_seconds: int = 300,
    ):
        self.current_key_id = current_key_id.strip()
        self.current_secret = current_secret
        self.previous_key_id = previous_key_id.strip()
        self.previous_secret = previous_secret
        self.expected_service_id = expected_service_id
        self.clock = clock
        self.nonce_factory = nonce_factory
        self.correlation_factory = correlation_factory
        self.clock_skew_seconds = clock_skew_seconds

    @classmethod
    def from_settings(cls) -> "DamHmacSigner":
        return cls(
            current_key_id=settings.DAM_HMAC_CURRENT_KEY_ID,
            current_secret=settings.DAM_HMAC_CURRENT_SECRET,
            previous_key_id=settings.DAM_HMAC_PREVIOUS_KEY_ID,
            previous_secret=settings.DAM_HMAC_PREVIOUS_SECRET,
            expected_service_id=settings.DAM_EXPECTED_SERVICE_ID,
            clock_skew_seconds=settings.DAM_HMAC_CLOCK_SKEW_SECONDS,
        )

    @classmethod
    def inbound_from_settings(cls) -> "DamHmacSigner":
        """Build the verifier for DAM -> Content requests.

        The outbound and inbound directions have independent rotation sets.
        Test/development environments created before the directional settings
        existed may still only provide ``DAM_HMAC_*``; retain that fallback.
        """
        return cls(
            current_key_id=(
                settings.DAM_SERVICE_HMAC_CURRENT_KEY_ID
                or settings.DAM_HMAC_CURRENT_KEY_ID
            ),
            current_secret=(
                settings.DAM_SERVICE_HMAC_CURRENT_SECRET
                or settings.DAM_HMAC_CURRENT_SECRET
            ),
            previous_key_id=(
                settings.DAM_SERVICE_HMAC_PREVIOUS_KEY_ID
                or settings.DAM_HMAC_PREVIOUS_KEY_ID
            ),
            previous_secret=(
                settings.DAM_SERVICE_HMAC_PREVIOUS_SECRET
                or settings.DAM_HMAC_PREVIOUS_SECRET
            ),
            expected_service_id="dam",
            clock_skew_seconds=settings.DAM_HMAC_CLOCK_SKEW_SECONDS,
        )

    def _secret_for_key(self, key_id: str) -> str:
        if key_id == self.current_key_id and self.current_secret:
            return self.current_secret
        if key_id == self.previous_key_id and self.previous_secret:
            return self.previous_secret
        raise DamContractError(
            "SERVICE_KEY_EXPIRED",
            "Service key is unknown or expired",
            401,
        )

    def sign(
        self,
        *,
        service_id: str,
        method: str,
        path: str,
        query_items: Mapping[str, Any] | Sequence[tuple[str, Any]] | None,
        body: Any | None,
        key_id: str | None = None,
        timestamp: int | None = None,
        nonce: uuid.UUID | None = None,
        correlation_id: uuid.UUID | None = None,
    ) -> dict[str, str]:
        resolved_key_id = key_id or self.current_key_id
        secret = self._secret_for_key(resolved_key_id)
        resolved_timestamp = int(self.clock()) if timestamp is None else timestamp
        resolved_nonce = nonce or self.nonce_factory()
        resolved_correlation = correlation_id or self.correlation_factory()
        body_hash = (
            hashlib.sha256(b"").hexdigest()
            if body is None
            else canonical_json_sha256(body)
        )
        raw = signing_string(
            method=method,
            path=path,
            query=canonical_query(query_items),
            body_hash=body_hash,
            timestamp=resolved_timestamp,
            nonce=resolved_nonce,
        )
        digest = hmac.new(
            secret.encode("utf-8"),
            raw.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "X-Service-Id": service_id,
            "X-Key-Id": resolved_key_id,
            "X-Timestamp": str(resolved_timestamp),
            "X-Nonce": str(resolved_nonce),
            "X-Content-Signature": f"v1={digest}",
            "X-Correlation-Id": str(resolved_correlation),
        }

    def verify(
        self,
        *,
        headers: Mapping[str, str],
        method: str,
        path: str,
        query_items: Mapping[str, Any] | Sequence[tuple[str, Any]] | None,
        raw_body: bytes,
    ) -> VerifiedDamRequest:
        normalized = {key.lower(): value for key, value in headers.items()}
        required = {
            "x-service-id",
            "x-key-id",
            "x-timestamp",
            "x-nonce",
            "x-content-signature",
            "x-correlation-id",
        }
        if not required.issubset(normalized):
            log_dam_security_event(
                event_type="signature",
                operation="inbound.verify",
                result="SERVICE_SIGNATURE_REQUIRED",
            )
            raise DamContractError(
                "SERVICE_SIGNATURE_REQUIRED",
                "Required service authentication headers are missing",
                401,
            )
        service_id = normalized["x-service-id"]
        if service_id != self.expected_service_id:
            log_dam_security_event(
                event_type="signature",
                operation="inbound.verify",
                result="SERVICE_ID_INVALID",
            )
            raise DamContractError(
                "SERVICE_ID_INVALID",
                "Service identity is not allowed",
                401,
            )
        key_id = normalized["x-key-id"]
        try:
            secret = self._secret_for_key(key_id)
        except DamContractError as exc:
            log_dam_security_event(
                event_type="signature",
                operation="inbound.verify",
                result=exc.code,
            )
            raise
        try:
            timestamp = int(normalized["x-timestamp"])
            nonce = uuid.UUID(normalized["x-nonce"])
            correlation_id = uuid.UUID(normalized["x-correlation-id"])
        except (TypeError, ValueError) as exc:
            log_dam_security_event(
                event_type="signature",
                operation="inbound.verify",
                result="SERVICE_HEADERS_INVALID",
            )
            raise DamContractError(
                "SERVICE_HEADERS_INVALID",
                "Service authentication headers are invalid",
                401,
            ) from exc
        if abs(int(self.clock()) - timestamp) > self.clock_skew_seconds:
            log_dam_security_event(
                event_type="signature",
                operation="inbound.verify",
                result="SERVICE_TIMESTAMP_INVALID",
            )
            raise DamContractError(
                "SERVICE_TIMESTAMP_INVALID",
                "Service request timestamp is outside the accepted window",
                401,
            )
        if raw_body:
            try:
                body_value = json.loads(raw_body)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise DamContractError(
                    "CONTRACT_BODY_INVALID",
                    "Contract body must be valid JSON",
                    422,
                ) from exc
            body_hash = canonical_json_sha256(body_value)
        else:
            body_hash = hashlib.sha256(b"").hexdigest()
        raw = signing_string(
            method=method,
            path=path,
            query=canonical_query(query_items),
            body_hash=body_hash,
            timestamp=timestamp,
            nonce=nonce,
        )
        expected = "v1=" + hmac.new(
            secret.encode("utf-8"),
            raw.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, normalized["x-content-signature"]):
            log_dam_security_event(
                event_type="signature",
                operation="inbound.verify",
                result="SERVICE_SIGNATURE_INVALID",
            )
            raise DamContractError(
                "SERVICE_SIGNATURE_INVALID",
                "Service signature is invalid",
                401,
            )
        return VerifiedDamRequest(
            service_id="dam",
            key_id=key_id,
            timestamp=timestamp,
            nonce=nonce,
            correlation_id=correlation_id,
            body_hash=body_hash,
        )


class DamInboundReceiptService:
    def __init__(
        self,
        *,
        clock: Callable[[], datetime] | None = None,
        nonce_ttl_seconds: int | None = None,
        event_ttl_days: int | None = None,
    ):
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.nonce_ttl_seconds = nonce_ttl_seconds or settings.DAM_NONCE_TTL_SECONDS
        self.event_ttl_days = event_ttl_days or settings.DAM_EVENT_RECEIPT_TTL_DAYS

    async def reserve_nonce(
        self,
        db: AsyncSession,
        *,
        verified: VerifiedDamRequest,
    ) -> InboundDamReceipt:
        now = self.clock()
        receipt = InboundDamReceipt(
            service_id=verified.service_id,
            key_id=verified.key_id,
            nonce=verified.nonce,
            event_id=None,
            request_body_hash=verified.body_hash,
            expires_at=now + timedelta(seconds=self.nonce_ttl_seconds),
        )
        try:
            async with db.begin_nested():
                db.add(receipt)
                await db.flush()
            return receipt
        except IntegrityError:
            existing = (
                await db.execute(
                    select(InboundDamReceipt).where(
                        InboundDamReceipt.service_id == verified.service_id,
                        InboundDamReceipt.key_id == verified.key_id,
                        InboundDamReceipt.nonce == verified.nonce,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None and _as_utc(existing.expires_at) <= _as_utc(now):
                existing.request_body_hash = verified.body_hash
                existing.expires_at = now + timedelta(seconds=self.nonce_ttl_seconds)
                await db.flush()
                return existing
            log_dam_security_event(
                event_type="replay",
                operation="inbound.nonce",
                result="SERVICE_NONCE_REPLAYED",
            )
            raise DamContractError(
                "SERVICE_NONCE_REPLAYED",
                "Service nonce was already used",
                401,
            )

    async def reserve_event(
        self,
        db: AsyncSession,
        *,
        verified: VerifiedDamRequest,
        event_id: uuid.UUID,
        dam_workspace_id: uuid.UUID,
    ) -> tuple[InboundDamReceipt, bool]:
        existing = (
            await db.execute(
                select(InboundDamReceipt).where(
                    InboundDamReceipt.service_id == verified.service_id,
                    InboundDamReceipt.event_id == event_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            if (
                existing.request_body_hash != verified.body_hash
                or existing.dam_workspace_id != dam_workspace_id
            ):
                log_dam_security_event(
                    event_type="replay",
                    operation="inbound.event",
                    result="IDEMPOTENCY_PAYLOAD_CONFLICT",
                    workspace_id=dam_workspace_id,
                )
                raise DamContractError(
                    "IDEMPOTENCY_PAYLOAD_CONFLICT",
                    "Event ID was already used with another payload",
                    409,
                )
            return existing, True

        receipt = InboundDamReceipt(
            service_id=verified.service_id,
            key_id=verified.key_id,
            nonce=None,
            event_id=event_id,
            dam_workspace_id=dam_workspace_id,
            request_body_hash=verified.body_hash,
            expires_at=self.clock() + timedelta(days=self.event_ttl_days),
        )
        try:
            async with db.begin_nested():
                db.add(receipt)
                await db.flush()
            return receipt, False
        except IntegrityError:
            existing = (
                await db.execute(
                    select(InboundDamReceipt).where(
                        InboundDamReceipt.service_id == verified.service_id,
                        InboundDamReceipt.event_id == event_id,
                    )
                )
            ).scalar_one()
            if (
                existing.request_body_hash != verified.body_hash
                or existing.dam_workspace_id != dam_workspace_id
            ):
                log_dam_security_event(
                    event_type="replay",
                    operation="inbound.event",
                    result="IDEMPOTENCY_PAYLOAD_CONFLICT",
                    workspace_id=dam_workspace_id,
                )
                raise DamContractError(
                    "IDEMPOTENCY_PAYLOAD_CONFLICT",
                    "Event ID was already used with another payload",
                    409,
                )
            return existing, True

    async def store_safe_response(
        self,
        db: AsyncSession,
        *,
        receipt: InboundDamReceipt,
        status_code: int,
        response_json: dict[str, Any],
    ) -> None:
        receipt.response_status = status_code
        receipt.safe_response_json = response_json
        await db.flush()


def require_real_mode_configuration() -> None:
    mode = settings.DAM_INTEGRATION_MODE.strip().lower()
    if mode not in {"compat", "real"}:
        raise DamContractError(
            "DAM_MODE_INVALID",
            "DAM integration mode must be compat or real",
            503,
        )
    if mode != "real":
        raise DamContractError(
            "DAM_REAL_MODE_DISABLED",
            "Real review integration is not enabled",
            409,
        )
    required = {
        "base_url": settings.DAM_API_BASE,
        "current_key_id": settings.DAM_HMAC_CURRENT_KEY_ID,
        "current_secret": settings.DAM_HMAC_CURRENT_SECRET,
        "previous_key_id": settings.DAM_HMAC_PREVIOUS_KEY_ID,
        "previous_secret": settings.DAM_HMAC_PREVIOUS_SECRET,
    }
    if any(not str(value).strip() for value in required.values()):
        raise DamContractError(
            "DAM_REAL_PREFLIGHT_FAILED",
            "Real integration prerequisites are incomplete",
            503,
        )
    if settings.DAM_HMAC_CURRENT_KEY_ID == settings.DAM_HMAC_PREVIOUS_KEY_ID:
        raise DamContractError(
            "DAM_REAL_PREFLIGHT_FAILED",
            "Current and previous key IDs must differ",
            503,
        )
    worker_readiness = read_worker_runtime_readiness()
    if (
        worker_readiness.get("worker_ready") is not True
        or not worker_runtime_identity_ready(worker_readiness)
    ):
        raise DamContractError(
            "DAM_REAL_PREFLIGHT_FAILED",
            "A fresh independent Content worker is required for real integration",
            503,
        )
    if not settings.DAM_CONTRACT_PROBE_VERIFIED:
        raise DamContractError(
            "DAM_REAL_PREFLIGHT_FAILED",
            "DAM contract probe has not been verified",
            503,
        )


class DamContractClient:
    def __init__(
        self,
        *,
        base_url: str,
        signer: DamHmacSigner,
        service_id: str = "content",
        http_client: httpx.AsyncClient | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.signer = signer
        self.service_id = service_id
        self.http_client = http_client

    @classmethod
    def from_settings(cls, *, http_client: httpx.AsyncClient | None = None) -> "DamContractClient":
        return cls(
            base_url=settings.DAM_API_BASE,
            signer=DamHmacSigner.from_settings(),
            service_id=settings.DAM_SERVICE_ID,
            http_client=http_client,
        )

    async def _request(
        self,
        *,
        operation: str,
        method: str,
        path: str,
        query: Mapping[str, Any] | None,
        body: dict[str, Any] | None,
        response_model: type[ResponseT],
        workspace_hash: str,
        idempotency_key: str | None = None,
    ) -> ResponseT:
        if not self.base_url:
            raise DamContractError(
                "DAM_REAL_PREFLIGHT_FAILED",
                "DAM base URL is not configured",
                503,
            )
        if method != "GET" and not idempotency_key:
            raise DamContractError(
                "IDEMPOTENCY_KEY_REQUIRED",
                "Contract write requires an idempotency key",
                500,
            )
        headers = self.signer.sign(
            service_id=self.service_id,
            method=method,
            path=path,
            query_items=query,
            body=body,
        )
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        content = canonical_json_bytes(body) if body is not None else None
        if content is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
        timeout = httpx.Timeout(
            timeout=settings.DAM_TOTAL_TIMEOUT_SECONDS,
            connect=settings.DAM_CONNECT_TIMEOUT_SECONDS,
        )
        started = time.monotonic()
        try:
            if self.http_client is not None:
                response = await self.http_client.request(
                    method,
                    f"{self.base_url}{path}",
                    params=query,
                    content=content,
                    headers=headers,
                    timeout=timeout,
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.request(
                        method,
                        f"{self.base_url}{path}",
                        params=query,
                        content=content,
                        headers=headers,
                    )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            latency_ms = int((time.monotonic() - started) * 1000)
            log_dam_security_event(
                event_type="transport",
                operation=operation,
                workspace_hash=workspace_hash,
                result="transport_error",
                latency_ms=latency_ms,
                retry_classification="retryable",
            )
            raise DamContractError(
                "DAM_TRANSPORT_RETRYABLE",
                "DAM request failed before a contract response was received",
                503,
                retryable=True,
            ) from exc
        latency_ms = int((time.monotonic() - started) * 1000)
        if response.status_code >= 400:
            try:
                error = DamErrorResponse.model_validate_json(
                    response.content,
                    strict=True,
                )
            except ValidationError as exc:
                raise DamContractError(
                    "CONTRACT_RESPONSE_INVALID",
                    "DAM error response violated the contract",
                    502,
                    retryable=response.status_code >= 500,
                ) from exc
            mapped_error = DamContractError(
                error.error.code,
                error.error.message,
                response.status_code,
                retryable=error.error.retryable
                and (response.status_code == 429 or response.status_code >= 500),
                retry_after_seconds=(
                    int(response.headers["Retry-After"])
                    if response.status_code == 429
                    and response.headers.get("Retry-After", "").isdigit()
                    else None
                ),
            )
            log_dam_security_event(
                event_type="contract",
                operation=operation,
                workspace_hash=workspace_hash,
                result=mapped_error.code,
                latency_ms=latency_ms,
                retry_classification=(
                    "retryable" if mapped_error.retryable else "terminal"
                ),
            )
            raise mapped_error
        try:
            parsed = response_model.model_validate_json(
                response.content,
                strict=True,
            )
        except ValidationError as exc:
            raise DamContractError(
                "CONTRACT_RESPONSE_INVALID",
                "DAM success response violated the contract",
                502,
            ) from exc
        log_dam_security_event(
            event_type="contract",
            operation=operation,
            workspace_hash=workspace_hash,
            result="ok",
            latency_ms=latency_ms,
            level=logging.INFO,
        )
        return parsed

    async def create_review_task(
        self,
        *,
        binding: DamActorBinding,
        request: DamReviewTaskCreate,
        idempotency_key: str,
    ) -> DamReviewTaskProjection:
        if request.actor.actor_id != binding.dam_actor_id:
            log_dam_security_event(
                event_type="cross_tenant",
                operation="D-01",
                result="ACTOR_BINDING_MISMATCH",
                workspace_id=binding.dam_workspace_id,
            )
            raise DamContractError("WORKSPACE_MISMATCH", "Actor binding mismatch", 403)
        if request.actor.workspace_id != binding.dam_workspace_id:
            log_dam_security_event(
                event_type="cross_tenant",
                operation="D-01",
                result="WORKSPACE_MISMATCH",
                workspace_id=binding.dam_workspace_id,
            )
            raise DamContractError("WORKSPACE_MISMATCH", "Workspace binding mismatch", 403)
        response = await self._request(
            operation="D-01",
            method="POST",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/review-tasks",
            query=None,
            body=request.model_dump(mode="json"),
            response_model=DamSingleResponse[DamReviewTaskProjection],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
            idempotency_key=idempotency_key,
        )
        return response.data

    async def get_review_task(
        self,
        *,
        binding: DamActorBinding,
        task_id: uuid.UUID,
    ) -> DamReviewTaskProjection:
        response = await self._request(
            operation="D-02",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/review-tasks/{task_id}",
            query=None,
            body=None,
            response_model=DamSingleResponse[DamReviewTaskProjection],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )
        return response.data

    async def list_media(
        self,
        *,
        binding: DamActorBinding,
        query: Mapping[str, Any],
    ) -> DamListResponse[DamMediaProjection]:
        return await self._request(
            operation="D-03",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/media",
            query=query,
            body=None,
            response_model=DamListResponse[DamMediaProjection],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )

    async def get_media(
        self,
        *,
        binding: DamActorBinding,
        media_id: uuid.UUID,
    ) -> DamMediaProjection:
        response = await self._request(
            operation="D-04",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/media/{media_id}",
            query=None,
            body=None,
            response_model=DamSingleResponse[DamMediaProjection],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )
        return response.data

    async def get_media_download(
        self,
        *,
        binding: DamActorBinding,
        media_id: uuid.UUID,
    ) -> DamShortLivedAccess:
        response = await self._request(
            operation="D-05",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/media/{media_id}/download",
            query=None,
            body=None,
            response_model=DamSingleResponse[DamShortLivedAccess],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )
        return response.data

    async def list_videos(
        self,
        *,
        binding: DamActorBinding,
        query: Mapping[str, Any],
    ) -> DamListResponse[DamFinishedVideoProjection]:
        return await self._request(
            operation="D-06",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/videos",
            query=query,
            body=None,
            response_model=DamListResponse[DamFinishedVideoProjection],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )

    async def get_video(
        self,
        *,
        binding: DamActorBinding,
        video_id: uuid.UUID,
    ) -> DamFinishedVideoProjection:
        response = await self._request(
            operation="D-07",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/videos/{video_id}",
            query=None,
            body=None,
            response_model=DamSingleResponse[DamFinishedVideoProjection],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )
        return response.data

    async def get_video_download(
        self,
        *,
        binding: DamActorBinding,
        video_id: uuid.UUID,
    ) -> DamShortLivedAccess:
        response = await self._request(
            operation="D-08",
            method="GET",
            path=f"/api/v1/dam/{binding.dam_workspace_id}/videos/{video_id}/download",
            query=None,
            body=None,
            response_model=DamSingleResponse[DamShortLivedAccess],
            workspace_hash=_workspace_hash(binding.dam_workspace_id),
        )
        return response.data


_dam_client_factory: Callable[[], DamContractClient] = DamContractClient.from_settings


def get_dam_contract_client() -> DamContractClient:
    return _dam_client_factory()


def set_dam_contract_client_factory(factory: Callable[[], DamContractClient]) -> None:
    global _dam_client_factory
    _dam_client_factory = factory
