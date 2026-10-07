"""Generic OpenAI-compatible asynchronous image adapter."""

from __future__ import annotations

import asyncio
import base64
import time
from io import BytesIO
from typing import Any, Awaitable, Callable
from urllib.parse import urljoin, urlparse

import httpx

from app.adapters.image.base import (
    GenerateImageRequest,
    GenerateImageResult,
    GenerateWithReferencesRequest,
)
from app.exceptions import AppError


def register() -> None:
    from app.adapters.image.registry import register_image_provider
    from app.config import settings

    def build(credentials: dict, model: str | None) -> AsyncImageProvider:
        return AsyncImageProvider(
            api_key=credentials.get("api_key", ""),
            base_url=credentials.get("base_url", ""),
            model=model or credentials.get("model") or settings.IMAGE_MODEL,
            submit_path=credentials.get("submit_path") or settings.IMAGE_SUBMIT_PATH,
            task_path_template=credentials.get("task_path_template") or settings.IMAGE_TASK_PATH_TEMPLATE,
            reference_field=credentials.get("reference_field") or "image",
            max_polls=int(credentials.get("max_polls") or settings.IMAGE_MAX_POLLS),
            poll_interval_seconds=float(credentials.get("poll_interval_seconds") or settings.IMAGE_POLL_INTERVAL_SECONDS),
            request_timeout_seconds=float(credentials.get("request_timeout_seconds") or settings.IMAGE_REQUEST_TIMEOUT_SECONDS),
            poll_retry_attempts=int(credentials.get("poll_retry_attempts") or settings.IMAGE_POLL_RETRY_ATTEMPTS),
            max_wait_seconds=float(credentials.get("max_wait_seconds") or settings.IMAGE_WALL_TIMEOUT_SECONDS),
        )

    register_image_provider("async_image", build)


_IMAGE_PAYLOAD_KEYS = ("b64_json", "base64", "image_base64", "url", "image_url")

_SIZE_MAP = {
    "1:1": ("1024x1024", 1024, 1024),
    "9:16": ("1024x1536", 1024, 1536),
    "3:4": ("1024x1536", 1024, 1536),
    "4:5": ("1024x1536", 1024, 1536),
    "16:9": ("1536x1024", 1536, 1024),
    "4:3": ("1536x1024", 1536, 1024),
    "3:2": ("1536x1024", 1536, 1024),
    "1.91:1": ("1536x1024", 1536, 1024),
    "2.35:1": ("1536x1024", 1536, 1024),
}


class AsyncImageProvider:
    provider_name = "async_image"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str = "",
        submit_path: str = "/v1/images/generations",
        task_path_template: str = "/v1/tasks/{task_id}",
        reference_field: str = "image",
        max_polls: int = 30,
        poll_interval_seconds: float = 2.0,
        request_timeout_seconds: float = 20.0,
        poll_retry_attempts: int = 3,
        max_wait_seconds: float = 600.0,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        if not api_key or not base_url:
            raise AppError(
                "PROVIDER_NOT_CONFIGURED",
                "异步图片服务尚未配置，请联系管理员完成运行时配置。",
                400,
            )
        self.api_key = api_key
        self.site_base_url = self._normalize_site_base(base_url)
        self.model = (model or "").strip()
        self.submit_path = submit_path
        self.task_path_template = task_path_template
        self.reference_field = reference_field or "image"
        self.max_polls = max(1, int(max_polls))
        self.poll_interval_seconds = max(0.0, float(poll_interval_seconds))
        self.request_timeout_seconds = max(1.0, float(request_timeout_seconds))
        self.poll_retry_attempts = max(1, int(poll_retry_attempts))
        self.max_wait_seconds = max(1.0, float(max_wait_seconds))
        self.transport = transport
        self.sleep = sleep
        self.last_task_id: str | None = None

    @staticmethod
    def _normalize_site_base(value: str) -> str:
        """Trim the base to a scheme+host root, keeping any real path prefix.

        This used to also strip a trailing ``/draw/v1`` and bare ``/v1``. That
        silently rewrote the configured host for every vendor: an operator who
        pointed ``IMAGE_BASE_URL`` at a gateway that genuinely lives under
        ``/v1`` got their path deleted. Endpoint paths now come from
        ``IMAGE_SUBMIT_PATH`` / ``IMAGE_TASK_PATH_TEMPLATE``, so the base is
        taken as given and only normalised for joining.
        """
        return value.strip().rstrip("/")

    def _endpoint(self, template: str) -> str:
        """Join one configured path onto the configured base.

        A leading ``/`` anchors at the host root (``https://host`` +
        ``/v1/tasks/x``); anything else is relative to the base
        (``https://host/v1`` + ``tasks/x``).
        """
        base = f"{self.site_base_url}/"
        if template.startswith("/"):
            parsed = urlparse(base)
            return f"{parsed.scheme}://{parsed.netloc}{template}"
        return urljoin(base, template)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    async def generate_image(self, req: GenerateImageRequest) -> GenerateImageResult:
        return await self._submit_and_poll(
            prompt=req.prompt,
            aspect_ratio=req.aspect_ratio,
            quality=req.quality,
            references=[],
        )

    async def generate_with_references(
        self,
        req: GenerateWithReferencesRequest,
    ) -> GenerateImageResult:
        if not req.references:
            raise AppError("NO_REFERENCES", "参考图不能为空。", 400)
        return await self._submit_and_poll(
            prompt=req.prompt,
            aspect_ratio=req.aspect_ratio,
            quality=req.quality,
            references=req.references,
        )

    async def _submit_and_poll(
        self,
        *,
        prompt: str,
        aspect_ratio: str,
        quality: str,
        references: list[bytes],
    ) -> GenerateImageResult:
        size, width, height = _SIZE_MAP.get(aspect_ratio, _SIZE_MAP["9:16"])
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "size": size,
            "quality": "high" if quality == "high" else "medium",
            "n": 1,
            "async": True,
        }
        if references:
            payload[self.reference_field] = [
                f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}"
                for raw in references
            ]

        timeout = httpx.Timeout(self.request_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout, transport=self.transport) as client:
            try:
                response = await client.post(
                    self._endpoint(self.submit_path),
                    headers=self._headers(),
                    json=payload,
                )
                response.raise_for_status()
                submission = self._payload(response)
            except AppError:
                raise
            except Exception as exc:
                raise AppError(
                    "IMAGE_PROVIDER_SUBMIT_FAILED",
                    "图片任务提交失败，请稍后重试。",
                    502,
                ) from exc

            task_id = self._task_id(submission)
            if not task_id:
                raise AppError(
                    "IMAGE_PROVIDER_INVALID_RESULT",
                    "图片服务未返回有效任务编号，请稍后重试。",
                    502,
                )
            self.last_task_id = task_id
            status_url = self._status_url(submission, task_id)

            deadline = time.monotonic() + self.max_wait_seconds
            poll_index = 0
            while poll_index < self.max_polls and time.monotonic() < deadline:
                if poll_index:
                    await self.sleep(self.poll_interval_seconds)
                task = None
                last_error: Exception | None = None
                for retry_index in range(self.poll_retry_attempts):
                    try:
                        response = await client.get(status_url, headers=self._headers())
                        response.raise_for_status()
                        task = self._payload(response)
                        break
                    except Exception as exc:
                        last_error = exc
                        if retry_index + 1 < self.poll_retry_attempts:
                            await self.sleep(min(self.poll_interval_seconds, 2.0) * (retry_index + 1))
                if task is None:
                    raise AppError(
                        "IMAGE_PROVIDER_POLL_FAILED",
                        "图片任务状态查询失败，请稍后重试。",
                        502,
                    ) from last_error

                poll_index += 1
                status = self._status(task)
                if status in {"submitted", "queued", "pending", "running", "processing", "in_progress"}:
                    continue
                if status in {"failed", "error", "cancelled", "canceled"}:
                    raise AppError(
                        "IMAGE_PROVIDER_FAILED",
                        "图片生成失败，可调整描述或参考图后重试。",
                        502,
                    )
                if status in {"completed", "complete", "succeeded", "success", "done"}:
                    raw = await self._result_bytes(client, task)
                    measured_width, measured_height, mime = self._measure(raw, width, height)
                    return GenerateImageResult(
                        image_bytes=raw,
                        mime_type=mime,
                        width=measured_width,
                        height=measured_height,
                        raw={
                            "provider_state": "completed",
                            "provider_task_id": task_id,
                            "model": self.model,
                        },
                    )
                raise AppError(
                    "IMAGE_PROVIDER_INVALID_RESULT",
                    "图片服务返回了无法识别的任务状态，请稍后重试。",
                    502,
                )

        raise AppError(
            "IMAGE_PROVIDER_TIMEOUT",
            "图片生成等待超时，任务可稍后重试。",
            504,
        )

    @staticmethod
    def _payload(response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except Exception as exc:
            raise AppError(
                "IMAGE_PROVIDER_INVALID_RESULT",
                "图片服务返回了无效响应，请稍后重试。",
                502,
            ) from exc
        if not isinstance(payload, dict):
            raise AppError("IMAGE_PROVIDER_INVALID_RESULT", "图片服务返回了无效响应，请稍后重试。", 502)
        return payload

    @classmethod
    def _candidates(cls, payload: dict[str, Any], depth: int = 0) -> list[dict[str, Any]]:
        """Every dict inside ``payload`` worth inspecting, wrappers before leaves.

        Vendors disagree on where they put the task id, status and result:
        ``{"task_id": …}``, ``{"data": {"task_id": …}}``,
        ``{"data": [{"task_id": …}]}`` (a one-element list), or
        ``{"data": {"result": {"images": [{"url": …}]}}}``. Rather than encode
        one vendor's nesting, callers search this flat candidate list for the
        key they need. ``depth`` bounds pathological/recursive payloads.
        """
        if depth > 4:
            return []
        found: list[dict[str, Any]] = []
        for key in ("data", "result", "output", "task", "images", "results", "candidates"):
            value = payload.get(key)
            entries = value if isinstance(value, list) else [value]
            for entry in entries:
                if isinstance(entry, dict):
                    found.extend(cls._candidates(entry, depth + 1))
                    found.append(entry)
        found.append(payload)
        return found

    @classmethod
    def _task_id(cls, payload: dict[str, Any]) -> str | None:
        for item in cls._candidates(payload):
            value = item.get("task_id") or item.get("id")
            if value:
                return str(value)
        return None

    @classmethod
    def _status(cls, payload: dict[str, Any]) -> str:
        candidates = cls._candidates(payload)
        for item in candidates:
            status = str(item.get("status") or item.get("state") or "").lower()
            if status:
                return status
        # The official Images completion response is protocol-shaped and may
        # omit a status field entirely, returning only ``created`` + a result
        # collection. Infer completion only from entries that actually carry an
        # image payload: a non-empty list alone is NOT completion — the async
        # submit response is ``{"data": [{"status": "submitted"}]}``, and
        # reading that as finished would skip the poll loop entirely.
        for item in candidates:
            for key in ("data", "images", "results", "output", "candidates"):
                value = item.get(key)
                entries = value if isinstance(value, list) else [value]
                for entry in entries:
                    if isinstance(entry, dict) and any(entry.get(k) for k in _IMAGE_PAYLOAD_KEYS):
                        return "completed"
        return ""

    def _status_url(self, payload: dict[str, Any], task_id: str) -> str:
        for item in self._candidates(payload):
            candidate = item.get("status_url") or item.get("task_url")
            if isinstance(candidate, str) and candidate:
                resolved = self._endpoint(candidate)
                if urlparse(resolved).netloc == urlparse(self.site_base_url).netloc:
                    return resolved
        return self._endpoint(self.task_path_template.format(task_id=task_id))

    async def _result_bytes(self, client: httpx.AsyncClient, payload: dict[str, Any]) -> bytes:
        candidates: list[Any] = []
        for item in self._candidates(payload):
            for key in ("data", "images", "results", "output"):
                value = item.get(key)
                if isinstance(value, list):
                    candidates.extend(value)
                elif isinstance(value, dict):
                    candidates.append(value)
            candidates.append(item)
        for item in candidates:
            if not isinstance(item, dict):
                continue
            encoded = item.get("b64_json") or item.get("base64") or item.get("image_base64")
            if isinstance(encoded, str) and encoded:
                if encoded.startswith("data:") and "," in encoded:
                    encoded = encoded.split(",", 1)[1]
                try:
                    raw = base64.b64decode(encoded, validate=True)
                except Exception:
                    continue
                if raw:
                    return raw
            # ``url`` may be a bare string or a list of candidates — the async
            # vendor returns ``{"images": [{"url": ["https://…"]}]}``.
            for key in ("url", "image_url"):
                value = item.get(key)
                for candidate in (value if isinstance(value, list) else [value]):
                    if not isinstance(candidate, str) or not candidate:
                        continue
                    response = await client.get(candidate)
                    response.raise_for_status()
                    if response.content:
                        return response.content
        raise AppError(
            "IMAGE_PROVIDER_INVALID_RESULT",
            "图片任务已结束，但没有返回可用图片，可稍后重试。",
            502,
        )

    @staticmethod
    def _measure(raw: bytes, width: int, height: int) -> tuple[int, int, str]:
        try:
            from PIL import Image

            with Image.open(BytesIO(raw)) as image:
                mime = Image.MIME.get(image.format or "", "image/png")
                return image.width, image.height, mime
        except Exception:
            mime = "image/jpeg" if raw.startswith(b"\xff\xd8\xff") else "image/png"
            return width, height, mime
