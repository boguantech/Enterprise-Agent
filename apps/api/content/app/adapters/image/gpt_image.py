"""OpenAI-compatible image adapter.

The adapter calls the Images HTTP endpoints directly instead of routing
through the OpenAI SDK. A few OpenAI-compatible gateways return slightly
non-standard JSON or expose only a subset of the SDK surface, while the
wire endpoints are still compatible enough for direct httpx calls.
"""

from __future__ import annotations

import base64
import json
import logging
import re
from io import BytesIO
from typing import Any

import httpx

from app.adapters.image.base import (
    GenerateImageRequest,
    GenerateImageResult,
    GenerateWithReferencesRequest,
    ImageAspect,
    UnsupportedReferenceMode,
)
from app.exceptions import AppError


def register() -> None:
    from app.adapters.image.registry import register_image_provider
    from app.config import settings

    def build(credentials: dict, model: str | None) -> GPTImageProvider:
        return GPTImageProvider(
            api_key=credentials.get("api_key", ""),
            base_url=credentials.get("base_url") or None,
            model=model or credentials.get("model") or settings.IMAGE_MODEL,
        )

    register_image_provider("openai", build)
    register_image_provider("openai_image", build)

logger = logging.getLogger(__name__)


_SIZE_MAP: dict[ImageAspect, tuple[str, int, int]] = {
    "1:1": ("1024x1024", 1024, 1024),
    "9:16": ("1024x1536", 1024, 1536),
    "3:4": ("1024x1536", 1024, 1536),
    "4:5": ("1024x1536", 1024, 1536),
    "16:9": ("1536x1024", 1536, 1024),
    "4:3": ("1536x1024", 1536, 1024),
    "3:2": ("1536x1024", 1536, 1024),
    # Wide landscape covers are rendered at the closest supported
    # provider size; the service layer crops to the exact target.
    "1.91:1": ("1536x1024", 1536, 1024),
    "2.35:1": ("1536x1024", 1536, 1024),
}


def _sniff_image_format(raw: bytes) -> tuple[str, str]:
    if not raw:
        return "png", "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "gif", "image/gif"
    if raw.startswith(b"RIFF") and len(raw) >= 12 and raw[8:12] == b"WEBP":
        return "webp", "image/webp"
    return "png", "image/png"


class GPTImageProvider:
    """OpenAI-compatible image-generation adapter."""

    provider_name = "openai_image"

    def __init__(self, api_key: str, base_url: str | None = None, model: str = ""):
        if not api_key:
            raise AppError("PROVIDER_NOT_CONFIGURED", "OpenAI API key is missing", 400)
        self.api_key = api_key
        self.base_url = base_url or "https://api.openai.com/v1"
        self.model = model
        self._proxy_image_models_cache: list[str] | None = None

    def _api_base_url(self) -> str:
        """Return a normalized OpenAI-compatible API base ending in /v1."""
        base = (self.base_url or "https://api.openai.com/v1").strip().rstrip("/")
        if not base:
            base = "https://api.openai.com/v1"
        if not base.endswith("/v1"):
            base = f"{base}/v1"
        return base

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    async def _list_proxy_image_models(self) -> list[str]:
        if self._proxy_image_models_cache is not None:
            return self._proxy_image_models_cache
        image_keywords = ("image", "dall", "sd", "flux", "stable-diffusion", "seedream")
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.get(f"{self._api_base_url()}/models", headers=self._headers())
                resp.raise_for_status()
                payload = self._coerce_json_payload(resp)
            data = payload.get("data") if isinstance(payload, dict) else []
            names = [
                str(item.get("id") or item.get("name") or "")
                for item in data
                if isinstance(item, dict)
            ]
            models = sorted({
                name for name in names
                if name and any(keyword in name.lower() for keyword in image_keywords)
            })
            self._proxy_image_models_cache = models
            return models
        except Exception as e:
            logger.debug("models probe failed: %s", e)
            self._proxy_image_models_cache = []
            return []

    @staticmethod
    def _looks_like_model_not_found(blob: str) -> bool:
        text = blob or ""
        text_lower = text.lower()
        if "model_not_found" in text_lower:
            return True
        if "model" in text_lower and ("does not exist" in text_lower or "not found" in text_lower):
            return True
        if "模型" in text and ("不存在" in text or "未找到" in text):
            return True
        return False

    @staticmethod
    def _looks_like_policy_block(blob: str) -> bool:
        text = blob or ""
        text_lower = text.lower()
        markers = (
            "content_policy_violation",
            "policy violation",
            "safety system",
            "moderation",
            "blocked",
            "forbidden content",
        )
        if any(marker in text_lower for marker in markers):
            return True
        return any(marker in text for marker in ("内容政策", "安全策略", "违规", "敏感内容", "审核未通过", "封禁"))

    async def _humanize_image_error(self, raw: str) -> str:
        """Convert raw provider errors into actionable Chinese text."""
        if self._looks_like_model_not_found(raw):
            available = await self._list_proxy_image_models()
            if available:
                avail_list = ", ".join(f"`{name}`" for name in available[:5])
                more = f"（共 {len(available)} 个）" if len(available) > 5 else ""
                return (
                    f"你配置的图片代理里没有模型 `{self.model}`。"
                    f"代理实际支持的图像模型：{avail_list}{more}。"
                    f"请到 Settings → Media Providers 调整 OpenAI 图片 provider 的 model。"
                )
            return (
                f"你配置的图片代理里没有模型 `{self.model}`，且代理未列出可用图像模型。"
                "请检查 base_url 是否指向兼容的 /v1 endpoint，或切换到其他图像 provider。"
            )
        if self._looks_like_policy_block(raw):
            return (
                "图片生成请求被上游安全策略拦截。请调整提示词，避免敏感、侵权、暴力、"
                "成人或平台禁止的内容；如果你使用的是第三方代理，也请检查该代理的内容审核规则。"
            )
        return f"图片生成失败：{raw[:300]}"

    @staticmethod
    def _coerce_json_payload(payload_or_response: Any) -> dict[str, Any]:
        """Coerce canonical and proxy-specific responses into a dict."""
        if isinstance(payload_or_response, httpx.Response):
            try:
                payload_or_response = payload_or_response.json()
            except Exception:
                payload_or_response = payload_or_response.text

        if isinstance(payload_or_response, dict):
            payload = dict(payload_or_response)
        elif isinstance(payload_or_response, str):
            text = payload_or_response.strip()
            if text.startswith("```"):
                text = re.sub(r"^```(?:json)?\s*", "", text)
                text = re.sub(r"\s*```$", "", text)
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                match = re.search(r"\{[\s\S]*\}", text)
                if not match:
                    raise
                payload = json.loads(match.group(0))
        else:
            raise TypeError(f"Unsupported image response payload: {type(payload_or_response)!r}")

        if not isinstance(payload, dict):
            raise TypeError("Image response JSON must be an object")

        if isinstance(payload.get("data"), list):
            return payload
        for key in ("images", "output", "result", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return {**payload, "data": value}
            if isinstance(value, dict):
                return {**payload, "data": [value]}
        if any(k in payload for k in ("b64_json", "base64", "image", "url")):
            return {**payload, "data": [payload]}
        return payload

    @staticmethod
    def _extract_image_ref(item: dict[str, Any]) -> tuple[str, str]:
        b64 = item.get("b64_json") or item.get("base64") or item.get("image_base64")
        if isinstance(b64, str) and b64:
            if "," in b64 and b64.lstrip().startswith("data:"):
                b64 = b64.split(",", 1)[1]
            return "b64", b64
        image = item.get("image")
        if isinstance(image, str) and image:
            if image.lstrip().startswith("data:"):
                return "b64", image.split(",", 1)[1]
            if len(image) > 200:
                return "b64", image
        url = item.get("url") or item.get("image_url")
        if isinstance(url, str) and url:
            return "url", url
        raise AppError(
            "IMAGE_PROVIDER_EMPTY",
            "图片接口响应缺少 b64_json / image / url 字段",
            502,
        )

    async def _decode_image_item(self, item: dict[str, Any]) -> bytes:
        kind, value = self._extract_image_ref(item)
        if kind == "b64":
            return base64.b64decode(value)
        async with httpx.AsyncClient(timeout=60.0) as client:
            got = await client.get(value)
            got.raise_for_status()
            return got.content

    @staticmethod
    def _measure_image(image_bytes: bytes, fallback_w: int, fallback_h: int) -> tuple[int, int, str]:
        try:
            from PIL import Image

            with Image.open(BytesIO(image_bytes)) as img:
                return img.size[0], img.size[1], (img.format or "").lower()
        except Exception:
            return fallback_w, fallback_h, "png"

    async def generate_image(self, req: GenerateImageRequest) -> GenerateImageResult:
        size, width, height = _SIZE_MAP.get(req.aspect_ratio, _SIZE_MAP["9:16"])
        api_quality = "high" if req.quality == "high" else "medium"
        body = {
            "model": self.model,
            "prompt": req.prompt,
            "size": size,
            "quality": api_quality,
            "n": 1,
        }

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                resp = await client.post(
                    f"{self._api_base_url()}/images/generations",
                    headers=self._headers(),
                    json=body,
                )
        except httpx.HTTPError as e:
            logger.error("image generation request failed: %s", e)
            detail = await self._humanize_image_error(str(e))
            raise AppError("IMAGE_PROVIDER_ERROR", detail, 502) from e

        if resp.status_code != 200:
            detail = await self._humanize_image_error(resp.text)
            raise AppError("IMAGE_PROVIDER_ERROR", detail, 502)

        try:
            payload = self._coerce_json_payload(resp)
        except Exception as e:
            raise AppError(
                "IMAGE_PROVIDER_ERROR",
                f"图片接口返回非标准 JSON：{resp.text[:300]}",
                502,
            ) from e

        items = payload.get("data") or []
        if not items or not isinstance(items[0], dict):
            raise AppError("IMAGE_PROVIDER_EMPTY", "图片接口未返回图片数据", 502)

        image_bytes = await self._decode_image_item(items[0])
        actual_w, actual_h, fmt = self._measure_image(image_bytes, width, height)
        mime = "image/png" if fmt != "jpeg" else "image/jpeg"
        return GenerateImageResult(
            image_bytes=image_bytes,
            mime_type=mime,
            width=actual_w,
            height=actual_h,
            raw={"model": self.model, "size": size, "quality": api_quality},
        )

    async def generate_with_references(
        self, req: GenerateWithReferencesRequest
    ) -> GenerateImageResult:
        if not req.references:
            raise AppError(
                "NO_REFERENCES",
                "generate_with_references requires at least one reference image",
                400,
            )

        size, width, height = _SIZE_MAP.get(req.aspect_ratio, _SIZE_MAP["9:16"])
        api_quality = "high" if req.quality == "high" else "medium"

        files: list[tuple[str, tuple[str, bytes, str]]] = []
        for idx, raw in enumerate(req.references):
            ext, mime = _sniff_image_format(raw)
            files.append(("image", (f"ref{idx}.{ext}", raw, mime)))

        data = {
            "model": self.model,
            "prompt": req.prompt,
            "size": size,
            "quality": api_quality,
            "n": "1",
        }

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                resp = await client.post(
                    f"{self._api_base_url()}/images/edits",
                    headers=self._headers(),
                    data=data,
                    files=files,
                )
        except httpx.ConnectError as e:
            logger.warning("/images/edits connect failed: %s", e)
            raise UnsupportedReferenceMode(
                "Provider proxy does not expose /v1/images/edits"
            ) from e
        except httpx.ReadError as e:
            logger.warning("/images/edits read failed: %s", e)
            raise UnsupportedReferenceMode(
                "Provider proxy refused image-edits payload"
            ) from e

        if resp.status_code == 404:
            raise UnsupportedReferenceMode(
                "Provider proxy returned 404 for /v1/images/edits"
            )
        if resp.status_code == 400 and self._looks_like_model_not_found(resp.text):
            available = await self._list_proxy_image_models()
            if available and self.model not in available:
                detail = await self._humanize_image_error(resp.text)
                raise AppError("IMAGE_PROVIDER_ERROR", detail, 502)
            raise UnsupportedReferenceMode(
                f"Model {self.model!r} unavailable on /v1/images/edits"
            )
        if resp.status_code != 200:
            detail = await self._humanize_image_error(resp.text)
            raise AppError("IMAGE_PROVIDER_ERROR", detail, 502)

        try:
            payload = self._coerce_json_payload(resp)
        except Exception as e:
            raise AppError(
                "IMAGE_PROVIDER_ERROR",
                f"图片编辑接口返回非标准 JSON：{resp.text[:300]}",
                502,
            ) from e

        items = payload.get("data") or []
        if not items or not isinstance(items[0], dict):
            raise AppError("IMAGE_PROVIDER_EMPTY", "图片编辑接口未返回图片数据", 502)

        image_bytes = await self._decode_image_item(items[0])
        actual_w, actual_h, fmt = self._measure_image(image_bytes, width, height)
        mime = "image/png" if fmt != "jpeg" else "image/jpeg"
        return GenerateImageResult(
            image_bytes=image_bytes,
            mime_type=mime,
            width=actual_w,
            height=actual_h,
            raw={
                "model": self.model,
                "size": size,
                "quality": api_quality,
                "endpoint": "edits",
                "reference_count": len(req.references),
            },
        )
