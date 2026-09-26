"""
Content 服务网关：DAM 调用 Content API 的出口。
用于审核结果回写、已发布脚本只读查询。
"""
import logging
import uuid
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from collections.abc import AsyncIterator, Callable, Mapping
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from config import settings
from integrations.contract import canonical_json_bytes, sign_request

logger = logging.getLogger(__name__)


class ContentGatewayError(ValueError):
    """Stable failure raised when the C-03/C-04 contract cannot be consumed."""


class VisualTagError(ContentGatewayError):
    def __init__(self, code: str, *, retryable: bool):
        super().__init__(code)
        self.retryable = retryable


class VisualTagResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tags: list[str] = Field(max_length=10)
    config_id: uuid.UUID


@dataclass(frozen=True)
class DeliveryOutcome:
    """Stable transport result consumed by the outbox state machine."""

    delivered: bool
    retryable: bool = True
    error_code: str = ""


class ContentScriptProjection(BaseModel):
    """Strict C-03/C-04 allowlist consumed by DAM.

    Content owns the source record. DAM only receives the fields needed for
    same-Workspace source validation and display; extra/private fields are
    rejected instead of silently becoming a second contract.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    publishing_job_id: uuid.UUID
    workspace_id: uuid.UUID
    creation_id: uuid.UUID
    content_type: Literal["script"]
    title: str = Field(min_length=1, max_length=512)
    approval_status: Literal["confirmed"]
    snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmed_at: datetime
    source_availability: Literal["available", "unavailable"]
    updated_at: datetime


class ContentContractMeta(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    request_id: uuid.UUID
    correlation_id: uuid.UUID
    contract_version: Literal["dam-content.v1"]


class ContentScriptListProjection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    data: list[ContentScriptProjection]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=200)
    meta: ContentContractMeta


class ContentScriptSingleProjection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    data: ContentScriptProjection
    meta: ContentContractMeta


def _projection_value(projection: ContentScriptProjection | Mapping[str, Any], key: str) -> Any:
    """Read a typed projection while keeping deterministic test doubles compatible."""
    if isinstance(projection, Mapping):
        return projection.get(key)
    return getattr(projection, key, None)


class ContentGateway:
    """
    封装 DAM → Content 的 HTTP 调用。
    所有请求使用 DAM → Content HMAC 服务鉴权。
    """

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        clock: Callable[[], float] = time.time,
        nonce_factory: Callable[[], uuid.UUID] = uuid.uuid4,
        correlation_factory: Callable[[], uuid.UUID] = uuid.uuid4,
    ):
        self.base_url = settings.CONTENT_API_BASE
        self.hmac_secret = getattr(settings, "DAM_SERVICE_HMAC_CURRENT_SECRET", "")
        self.hmac_key_id = getattr(settings, "DAM_SERVICE_HMAC_CURRENT_KEY_ID", "dam-content-current")
        self._http_client = http_client
        self._clock = clock
        self._nonce_factory = nonce_factory
        self._correlation_factory = correlation_factory

    @asynccontextmanager
    async def _client(self) -> AsyncIterator[httpx.AsyncClient]:
        if self._http_client is not None:
            yield self._http_client
            return
        async with httpx.AsyncClient(timeout=10) as client:
            yield client

    def _signed_headers(self, method: str, path: str, params: dict | None, body: dict | None = None) -> dict:
        return sign_request(
            secret=self.hmac_secret,
            service_id="dam",
            key_id=self.hmac_key_id,
            method=method,
            path=path,
            query=params,
            body=body,
            timestamp=int(self._clock()),
            nonce=str(self._nonce_factory()),
            correlation_id=str(self._correlation_factory()),
        )

    async def deliver_event(self, event_type: str, payload: dict[str, Any]) -> DeliveryOutcome:
        """Deliver one persisted outbox event without rebuilding its identity."""
        if event_type == "review.callback":
            path = "/api/v1/publish/callback"
        elif event_type.startswith(("media.", "video.")):
            path = "/api/v1/integrations/dam/events"
        else:
            logger.error("unsupported outbox event type=%s", event_type)
            return DeliveryOutcome(False, retryable=False, error_code="UNSUPPORTED_EVENT_TYPE")
        try:
            async with self._client() as client:
                headers = self._signed_headers("POST", path, {}, payload)
                headers["Idempotency-Key"] = str(payload.get("event_id") or uuid.uuid4())
                response = await client.post(
                    f"{self.base_url}{path}",
                    content=canonical_json_bytes(payload),
                    headers=headers,
                )
                if response.status_code in (200, 201, 202, 204):
                    return DeliveryOutcome(True, retryable=False)
                if response.status_code == 429 or response.status_code == 408:
                    return DeliveryOutcome(False, retryable=True, error_code=f"CONTENT_HTTP_{response.status_code}")
                if 500 <= response.status_code <= 599:
                    return DeliveryOutcome(False, retryable=True, error_code="CONTENT_HTTP_5XX")
                if 400 <= response.status_code <= 499:
                    return DeliveryOutcome(False, retryable=False, error_code="CONTENT_HTTP_4XX")
                return DeliveryOutcome(False, retryable=True, error_code="CONTENT_HTTP_UNEXPECTED")
        except httpx.TimeoutException:
            logger.error(
                "content_gateway outbox timeout event_type=%s",
                event_type,
            )
            return DeliveryOutcome(False, retryable=True, error_code="CONTENT_TIMEOUT")
        except httpx.RequestError as exc:
            logger.error(
                "content_gateway outbox delivery failed event_type=%s error_type=%s",
                event_type,
                type(exc).__name__,
            )
            return DeliveryOutcome(False, retryable=True, error_code="CONTENT_NETWORK_ERROR")
        except Exception as exc:
            logger.error(
                "content_gateway outbox delivery failed event_type=%s error_type=%s",
                event_type,
                type(exc).__name__,
            )
            return DeliveryOutcome(False, retryable=True, error_code="CONTENT_GATEWAY_ERROR")
    async def generate_visual_tags(self, *, workspace_id: uuid.UUID, actor_id: uuid.UUID,
                                   upload_task_id: uuid.UUID, image: str) -> list[str]:
        path = "/api/v1/integrations/dam/visual-tags"
        body = {"contract_version": "dam-content.v1", "workspace_id": str(workspace_id),
                "actor_id": str(actor_id), "upload_task_id": str(upload_task_id), "image": image}
        try:
            async with self._client() as client:
                response = await client.post(f"{self.base_url}{path}", content=canonical_json_bytes(body),
                                             headers=self._signed_headers("POST", path, {}, body), timeout=100)
            if response.status_code != 200:
                raise VisualTagError(f"CONTENT_VISION_HTTP_{response.status_code}",
                                     retryable=response.status_code in (408, 429) or response.status_code >= 500)
            payload = response.json()
            ContentContractMeta.model_validate_json(__import__("json").dumps(payload["meta"]))
            return VisualTagResponse.model_validate(payload["data"]).tags
        except VisualTagError:
            raise
        except httpx.HTTPError as exc:
            raise VisualTagError("CONTENT_VISION_UNAVAILABLE", retryable=True) from exc
        except (ValueError, KeyError) as exc:
            raise VisualTagError("CONTENT_VISION_INVALID_RESPONSE", retryable=False) from exc

    async def notify_review_result(
        self,
        target_type: str,
        target_id: uuid.UUID,
        action: str,
        reject_reason: str = "",
        review_comment: str = "",
        *,
        review_task_id: uuid.UUID,
        workspace_id: uuid.UUID,
        reviewer_id: uuid.UUID,
        reviewer_role: str,
        snapshot_hash: str | None = None,
    ) -> bool:
        """
        审核完成后回写 Content 域，通知 proposal/script 状态更新。
        旧: 同进程内直接调用 on_proposal_approved / on_script_approved
        新: HTTP POST 到 Content 服务
        """
        path = "/api/v1/publish/callback"
        url = f"{self.base_url}{path}"
        try:
            if not snapshot_hash:
                detail = await self.get_script_detail(workspace_id, target_id)
                snapshot_hash = str(_projection_value(detail, "snapshot_hash") or "") if detail else ""
            if len(snapshot_hash) != 64:
                logger.error("Content review callback missing immutable snapshot hash")
                return False
            now = datetime.now(timezone.utc)
            event_id = uuid.uuid4()
            payload = {
            "contract_version": "dam-content.v1",
            "event_id": str(event_id),
            "correlation_id": str(uuid.uuid4()),
            "workspace_id": str(workspace_id),
            "review_task_id": str(review_task_id),
            "source_submission_id": str(target_id),
            "snapshot_hash": snapshot_hash,
            "approval_status": "approved" if action == "approve" else "rejected",
            "task_version": 1,
            "review_comment": review_comment or None,
            "reject_reason": reject_reason or None,
            "reviewer": {"reviewer_id": str(reviewer_id)},
            "reviewed_at": now.isoformat(),
            "actor": {
                "actor_id": str(reviewer_id), "actor_type": "user",
                "origin_domain": "dam", "workspace_id": str(workspace_id),
                "role_snapshot": reviewer_role, "origin_actor_id": str(reviewer_id),
            },
            }
            async with self._client() as client:
                headers = self._signed_headers("POST", path, {}, payload)
                headers["Idempotency-Key"] = f"dam-review:{review_task_id}:1"
                resp = await client.post(url, content=canonical_json_bytes(payload), headers=headers)
                if resp.status_code not in (200, 201, 204):
                    logger.error("content_gateway notify_review_result failed status=%d", resp.status_code)
                    return False
                return True
        except Exception as e:
            logger.exception("content_gateway notify_review_result error_type=%s", type(e).__name__)
            return False

    async def get_published_scripts(
        self,
        workspace_id: uuid.UUID,
        page: int = 1,
        page_size: int = 50,
    ) -> ContentScriptListProjection:
        """
        C-03: 获取 Content 域已发布脚本列表（DAM 只读消费）。

        22 号契约 C-03 接口调用
        """
        path = "/api/v1/publish/jobs"
        offset = (page - 1) * page_size
        params = {
            "workspace_id": str(workspace_id),
            "content_type": "script",
            "approval_status": "confirmed",
            "limit": str(page_size),
            "offset": str(offset),
        }
        url = f"{self.base_url}{path}"

        try:
            async with self._client() as client:
                resp = await client.get(
                    url,
                    params=params,
                    headers=self._signed_headers("GET", path, params)
                )
                if resp.status_code == 200:
                    projection = ContentScriptListProjection.model_validate_json(resp.content, strict=True)
                    if any(item.workspace_id != workspace_id for item in projection.data):
                        raise ContentGatewayError("C-03 response Workspace mismatch")
                    return projection
                raise ContentGatewayError(f"C-03 returned HTTP {resp.status_code}")
        except ContentGatewayError:
            raise
        except (ValidationError, TypeError, ValueError) as exc:
            logger.error("content_gateway get_published_scripts contract invalid: %s", type(exc).__name__)
            raise ContentGatewayError("C-03 response contract invalid") from exc
        except httpx.HTTPError as exc:
            logger.error("content_gateway get_published_scripts transport failure: %s", type(exc).__name__)
            raise ContentGatewayError("C-03 transport unavailable") from exc

    async def get_script_detail(
        self,
        workspace_id: uuid.UUID,
        script_id: uuid.UUID,
    ) -> ContentScriptProjection | None:
        """
        C-04: 获取单个已发布脚本详情。

        22 号契约 C-04 接口调用
        """
        path = f"/api/v1/publish/jobs/{script_id}"
        url = f"{self.base_url}{path}"

        try:
            async with self._client() as client:
                resp = await client.get(
                    url,
                    headers=self._signed_headers("GET", path, {})
                )
                if resp.status_code == 200:
                    payload = ContentScriptSingleProjection.model_validate_json(resp.content, strict=True)
                    if payload.data.workspace_id != workspace_id:
                        raise ContentGatewayError("C-04 response Workspace mismatch")
                    return payload.data
                if resp.status_code == 404:
                    return None
                raise ContentGatewayError(f"C-04 returned HTTP {resp.status_code}")
        except ContentGatewayError:
            raise
        except (ValidationError, TypeError, ValueError) as exc:
            logger.error("content_gateway get_script_detail contract invalid: %s", type(exc).__name__)
            raise ContentGatewayError("C-04 response contract invalid") from exc
        except httpx.HTTPError as exc:
            logger.error("content_gateway get_script_detail transport failure: %s", type(exc).__name__)
            raise ContentGatewayError("C-04 transport unavailable") from exc


# 全局单例
content_gateway = ContentGateway()

