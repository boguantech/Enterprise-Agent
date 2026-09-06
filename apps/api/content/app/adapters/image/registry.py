"""Runtime registry for image-provider adapters.

The application depends on the ImageProvider protocol, not on a fixed list of
vendors. Built-ins register themselves when imported; deployments may load
additional adapters through ``IMAGE_PROVIDER_ADAPTER_MODULES``.
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Callable
from typing import Any

from app.adapters.image.base import ImageProvider
from app.exceptions import AppError

ImageProviderBuilder = Callable[[dict[str, Any], str | None], ImageProvider]

_BUILDERS: dict[str, ImageProviderBuilder] = {}
_LOADED_EXTERNAL_MODULES = False


def register_image_provider(
    code: str,
    builder: ImageProviderBuilder,
) -> None:
    normalized = str(code).strip()
    if not normalized:
        raise ValueError("image provider code must not be empty")
    _BUILDERS[normalized] = builder


def load_image_provider_modules() -> None:
    """Import deployment-provided adapter modules once.

    Modules register adapters through ``register_image_provider``. Import
    failures are surfaced as configuration errors instead of being silently
    converted into an unknown-provider branch.
    """

    global _LOADED_EXTERNAL_MODULES
    if _LOADED_EXTERNAL_MODULES:
        return
    _LOADED_EXTERNAL_MODULES = True
    raw = os.getenv("IMAGE_PROVIDER_ADAPTER_MODULES", "")
    for module_name in (item.strip() for item in raw.split(",")):
        if not module_name:
            continue
        try:
            importlib.import_module(module_name)
        except Exception as exc:  # pragma: no cover - deployment failure path
            raise AppError(
                "IMAGE_PROVIDER_ADAPTER_LOAD_FAILED",
                f"图片 Provider 适配器加载失败: {module_name}",
                500,
            ) from exc


def registered_image_provider_codes() -> tuple[str, ...]:
    load_image_provider_modules()
    return tuple(sorted(_BUILDERS))


def build_image_provider(
    code: str,
    credentials: dict[str, Any],
    *,
    model: str | None = None,
) -> ImageProvider:
    load_image_provider_modules()
    builder = _BUILDERS.get(str(code).strip())
    if builder is None:
        raise AppError(
            "IMAGE_PROVIDER_UNAVAILABLE",
            "当前图片 Provider 未注入可用适配器。",
            400,
        )
    return builder(credentials, model)
