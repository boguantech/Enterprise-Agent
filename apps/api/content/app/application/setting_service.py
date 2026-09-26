from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Mapping

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_config import LLMConfig
from app.models.media_capability_default import MediaCapabilityDefault
from app.models.media_provider_config import MediaProviderConfig
from app.models.model_scene_config import ModelSceneConfig
from app.application.safe_projection import safe_business_error, safe_endpoint_url
from app.application.channel_secrets import (
    decrypt_secret,
    encrypt_secret,
    encrypt_secret_map,
)
from app.application.provider_access_service import assert_provider_authorized
from app.schemas.setting import (
    LLMConfigCreate,
    LLMConfigResponse,
    LLMConfigUpdate,
    LLMSceneConfigsResponse,
    LLMSceneConfigsUpdate,
    MODEL_TYPE_LABELS,
    MediaCapabilitiesResponse,
    MediaCapabilitiesUpdateRequest,
    MediaCapabilityConfig,
    MediaCapabilityOption,
    ModelTypeConfig,
    SceneSection,
    SYSTEM_SCENES,
    PREDICTION_PROFILE_DEFAULT,
    PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE,
    PREDICTION_PROVIDER_UNAVAILABLE_ERROR_CODE,
    PREDICTION_SETTINGS_DEFAULTS,
    PredictionProviderMetadata,
    PredictionSettingsResponse,
    PredictionSettingsUpdate,
    PredictionSettingsValues,
    PredictionProfile,
)
from app.schemas.prediction import APPROVED_PREDICTION_PROFILES

logger = logging.getLogger(__name__)


def _decrypt_llm_api_key(value: str | None) -> str:
    try:
        return decrypt_secret(value)
    except Exception:
        return ""


@dataclass(frozen=True)
class ResolvedLLMConfig:
    """Detached adapter inputs so scene overrides never dirty LLMConfig."""

    id: uuid.UUID
    label: str
    provider: str
    api_key: str | None
    base_url: str
    model_name: str
    is_active: bool
    is_approved: bool
    source: str = "global_scene_default"


def _to_response(config: LLMConfig) -> LLMConfigResponse:
    return LLMConfigResponse(
        id=str(config.id),
        label=config.label,
        provider=config.provider,
        has_key=bool(config.api_key),
        base_url=safe_endpoint_url(config.base_url),
        model_name=config.model_name,
        is_active=config.is_active,
        # Older detached projections (and historical callers) may not carry
        # the approval column.  Treat an absent value as unapproved so the
        # safe response remains fail-closed without leaking credentials.
        is_approved=bool(getattr(config, "is_approved", False)),
    )


def _ensure_credential(api_key: str | None, provider: str | None) -> None:
    """Reject blank credentials before any upstream request or DB mutation."""

    if str(provider or "").strip().lower() != "ollama" and not str(api_key or "").strip():
        raise HTTPException(status_code=400, detail="请先填写有效的 API 凭证")


# Marker label for the auto-managed mirror row (visible to the user in
# the provider list so the "linked from Gemini" intent is obvious).
_GOOGLE_MIRROR_LABEL = "Google (linked from LLM Gemini)"
_OPENAI_IMAGE_MIRROR_LABEL = "OpenAI Image (linked from LLM OpenAI)"
# Structural markers stored in defaults JSON. THIS is what we filter on
# when deciding whether a row is auto-managed — labels can be edited by
# users, defaults._managed_by is treated as opaque server state.
_GEMINI_MIRROR_MANAGED_BY = "gemini_llm_mirror"
_OPENAI_MIRROR_MANAGED_BY = "openai_llm_mirror"
# Backwards-compat alias — older code paths import this name.
_MIRROR_MANAGED_BY = _GEMINI_MIRROR_MANAGED_BY


def _is_mirror_managed(row: MediaProviderConfig, marker: str = _GEMINI_MIRROR_MANAGED_BY) -> bool:
    return bool((row.defaults or {}).get("_managed_by") == marker)


async def _sync_google_media_mirror(db: AsyncSession) -> None:
    """Mirror the user's Gemini LLM credential into a hidden ``google``
    ``media_provider_configs`` row so Veo / Nano Banana show up as
    image_gen / video_gen options without forcing the user to re-enter
    the same key in two places. Idempotent — call after any LLM CRUD
    that touches a ``provider='gemini'`` row.

    Safety contract: this function only reads/writes/deletes rows tagged
    ``defaults._managed_by == "gemini_llm_mirror"``. A user-created
    ``provider='google'`` row (e.g. someone configured their own Google
    API key separately) is invisible to this function — it survives any
    LLM-side change. Multiple mirror rows are also tolerated: the first
    is updated, extras are dropped (the schema doesn't enforce
    uniqueness, but a single mirror is the only meaningful state).
    """
    gemini_result = await db.execute(
        select(LLMConfig)
        .where(LLMConfig.provider == "gemini")
        .order_by(LLMConfig.updated_at.desc())
        .limit(1)
    )
    gemini = gemini_result.scalar_one_or_none()

    # Load ALL google rows, then filter to the auto-managed ones in
    # Python — Postgres JSON path operators are easy to get wrong (the
    # `->>` text cast vs `->` json operator catches people out) and
    # this query runs at most a handful of times per LLM CRUD call.
    candidates = (
        await db.execute(
            select(MediaProviderConfig).where(
                MediaProviderConfig.provider == "google"
            )
        )
    ).scalars().all()
    mirrors = [r for r in candidates if _is_mirror_managed(r)]

    if gemini:
        creds = {"api_key": decrypt_secret(gemini.api_key)}
        defaults = {"aspect_ratio": "portrait", "_managed_by": _GEMINI_MIRROR_MANAGED_BY}
        if not mirrors:
            db.add(MediaProviderConfig(
                provider="google",
                label=_GOOGLE_MIRROR_LABEL,
                credentials=encrypt_secret_map(creds),
                defaults=defaults,
                is_active=True,
                secret_version="enc:v1",
                secret_redacted=True,
            ))
        else:
            # Update the first managed row, drop any extras.
            primary, *extras = mirrors
            primary.credentials = encrypt_secret_map(creds)
            primary.secret_version = "enc:v1"
            primary.secret_redacted = True
            primary.defaults = defaults
            primary.is_active = True
            # Refresh label only when it still matches the marker — a
            # human-edited label is left alone.
            if primary.label == _GOOGLE_MIRROR_LABEL or not primary.label:
                primary.label = _GOOGLE_MIRROR_LABEL
            for extra in extras:
                await db.delete(extra)
    else:
        # No gemini LLM left — drop ONLY the mirror-managed rows.
        # User-created google rows are untouched.
        for m in mirrors:
            await db.delete(m)


async def _sync_openai_image_mirror(db: AsyncSession) -> None:
    """Remove legacy LLM-managed ``openai_image`` mirrors.

    Current provider discipline keeps text / vision / tagging credentials in
    ``llm_configs`` and image generation credentials in media providers. In
    particular, codexapis may be stored as provider="openai" because it is
    OpenAI Chat-compatible, but it must never be mirrored into image_gen.

    The function name is kept for existing call sites. It is now a cleanup
    hook: delete only rows tagged ``defaults._managed_by ==
    "openai_llm_mirror"`` and leave all user-created ``openai_image`` rows
    untouched.
    """
    candidates = (
        await db.execute(
            select(MediaProviderConfig).where(
                MediaProviderConfig.provider == "openai_image"
            )
        )
    ).scalars().all()
    mirrors = [r for r in candidates if _is_mirror_managed(r, _OPENAI_MIRROR_MANAGED_BY)]
    for m in mirrors:
        await db.delete(m)


async def list_llm_configs(db: AsyncSession) -> list[LLMConfigResponse]:
    result = await db.execute(select(LLMConfig).order_by(LLMConfig.created_at))
    configs = result.scalars().all()
    return [_to_response(c) for c in configs]


async def create_llm_config(db: AsyncSession, data: LLMConfigCreate) -> LLMConfigResponse:
    _ensure_credential(data.api_key, data.provider)
    # Deactivate all existing configs, new one becomes active
    all_result = await db.execute(select(LLMConfig))
    for c in all_result.scalars().all():
        c.is_active = False

    config = LLMConfig(
        label=data.label,
        provider=data.provider,
        api_key=encrypt_secret(data.api_key),
        base_url=data.base_url,
        model_name=data.model_name,
        is_active=True,
        is_approved=bool(data.is_approved),
        secret_version="enc:v1",
        secret_redacted=True,
    )
    db.add(config)
    await db.flush()  # need config.id before sync
    if data.provider == "gemini":
        await _sync_google_media_mirror(db)
    if data.provider == "openai":
        await _sync_openai_image_mirror(db)
    await db.commit()
    await db.refresh(config)
    return _to_response(config)


async def update_llm_config(
    db: AsyncSession, config_id: uuid.UUID, data: LLMConfigUpdate
) -> LLMConfigResponse:
    result = await db.execute(select(LLMConfig).where(LLMConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="LLM config not found")

    next_provider = data.provider if data.provider is not None else config.provider
    next_api_key = (
        data.api_key
        if data.api_key is not None
        else decrypt_secret(config.api_key)
    )
    _ensure_credential(next_api_key, next_provider)

    # Capture the *old* providers before mutating — we need to re-sync
    # both mirrors when the user flips a row's provider away from
    # gemini / openai.
    was_gemini = config.provider == "gemini"
    was_openai = config.provider == "openai"

    if data.label is not None:
        config.label = data.label
    if data.provider is not None:
        config.provider = data.provider
    if data.api_key is not None:
        config.api_key = encrypt_secret(data.api_key)
        config.secret_version = "enc:v1"
        config.secret_redacted = True
    if data.base_url is not None:
        config.base_url = data.base_url
    if data.model_name is not None:
        config.model_name = data.model_name
    if data.is_approved is not None:
        config.is_approved = data.is_approved

    if was_gemini or config.provider == "gemini":
        await db.flush()
        await _sync_google_media_mirror(db)
    if was_openai or config.provider == "openai":
        await db.flush()
        await _sync_openai_image_mirror(db)
    await db.commit()
    await db.refresh(config)
    return _to_response(config)


async def delete_llm_config(db: AsyncSession, config_id: uuid.UUID) -> None:
    result = await db.execute(select(LLMConfig).where(LLMConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="LLM config not found")

    if config.is_active:
        # Auto-activate another config if one exists
        other = await db.execute(select(LLMConfig).where(LLMConfig.id != config_id).limit(1))
        next_config = other.scalar_one_or_none()
        if next_config:
            next_config.is_active = True

    was_gemini = config.provider == "gemini"
    was_openai = config.provider == "openai"
    await db.delete(config)
    if was_gemini:
        await db.flush()
        await _sync_google_media_mirror(db)
    if was_openai:
        await db.flush()
        await _sync_openai_image_mirror(db)
    await db.commit()


async def activate_llm_config(db: AsyncSession, config_id: uuid.UUID) -> LLMConfigResponse:
    result = await db.execute(select(LLMConfig).where(LLMConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="LLM config not found")

    # Deactivate all
    all_result = await db.execute(select(LLMConfig))
    for c in all_result.scalars().all():
        c.is_active = False

    config.is_active = True
    # Re-sync mirrors — activation can flip which OpenAI/Gemini key the
    # mirror should follow.
    await db.flush()
    await _sync_google_media_mirror(db)
    await _sync_openai_image_mirror(db)
    await db.commit()
    await db.refresh(config)
    return _to_response(config)


async def get_scene_configs(db: AsyncSession, language: str = "zh-CN") -> LLMSceneConfigsResponse:
    from app.apps.registry import AppRegistry
    from app.schemas.setting import pick_label

    # Load all existing config rows indexed by (scene_key, model_type)
    rows_result = await db.execute(select(ModelSceneConfig))
    rows: dict[tuple[str, str], ModelSceneConfig] = {
        (r.scene_key, r.model_type): r for r in rows_result.scalars().all()
    }

    # Load all LLM configs for label lookup
    configs_result = await db.execute(select(LLMConfig))
    configs_by_id: dict[str, LLMConfig] = {str(c.id): c for c in configs_result.scalars().all()}

    def _mt_label(mt: str) -> str:
        return pick_label(MODEL_TYPE_LABELS.get(mt, mt), language)

    sections: list[SceneSection] = []
    # Guard against duplicate scene_keys (would trip Alpine x-for's
    # :key uniqueness check). Caused a "Duplicate key" warning when
    # ``asset_tagging`` was registered both as a system scene and an
    # app scene — kept here even after that fix so a future addition
    # can't silently re-introduce the same bug.
    seen_keys: set[str] = set()

    # System scenes first
    for scene_key, sys_def in SYSTEM_SCENES.items():
        if scene_key in seen_keys:
            continue
        seen_keys.add(scene_key)
        model_configs = []
        for mt in sys_def["model_types"]:
            row = rows.get((scene_key, mt))
            config_id = str(row.config_id) if row and row.config_id else None
            model_configs.append(ModelTypeConfig(
                model_type=mt,
                model_type_label=_mt_label(mt),
                config_id=config_id,
                config_label=configs_by_id[config_id].label if config_id and config_id in configs_by_id else None,
                model_name=row.model_name if row else None,
            ))
        sections.append(SceneSection(
            scene_key=scene_key,
            label=pick_label(sys_def["label"], language),
            icon=sys_def["icon"],
            scene_type="system",
            model_configs=model_configs,
        ))

    # Active app scenes — localize each app's name via its registry helper
    app_lang = "en" if (language or "").lower().startswith("en") else "zh"
    for app in AppRegistry.list_apps():
        if app.status != "active":
            continue
        if app.app_id in seen_keys:
            continue
        seen_keys.add(app.app_id)
        localized_app = app.localized(app_lang)
        model_configs = []
        for mt in localized_app.required_model_types:
            row = rows.get((localized_app.app_id, mt))
            config_id = str(row.config_id) if row and row.config_id else None
            model_configs.append(ModelTypeConfig(
                model_type=mt,
                model_type_label=_mt_label(mt),
                config_id=config_id,
                config_label=configs_by_id[config_id].label if config_id and config_id in configs_by_id else None,
                model_name=row.model_name if row else None,
            ))
        sections.append(SceneSection(
            scene_key=localized_app.app_id,
            label=localized_app.name,
            icon=localized_app.icon,
            scene_type="app",
            model_configs=model_configs,
        ))

    return LLMSceneConfigsResponse(sections=sections)


async def update_scene_configs(db: AsyncSession, data: LLMSceneConfigsUpdate, language: str = "zh-CN") -> LLMSceneConfigsResponse:
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    for upd in data.updates:
        config_id = uuid.UUID(upd.config_id) if upd.config_id else None
        if upd.scene_key == "oransim_prediction" and config_id:
            await _get_approved_provider(db, config_id, upd.model_name)
        # Clearing the endpoint also clears the model override — a row with a
        # model_name but no config_id would be orphaned.
        model_name = upd.model_name if config_id else None
        stmt = (
            pg_insert(ModelSceneConfig)
            .values(
                scene_key=upd.scene_key,
                model_type=upd.model_type,
                config_id=config_id,
                model_name=model_name,
            )
            .on_conflict_do_update(
                index_elements=["scene_key", "model_type"],
                set_={"config_id": config_id, "model_name": model_name},
            )
        )
        await db.execute(stmt)
    await db.commit()
    return await get_scene_configs(db, language=language)


# ── Media capability defaults (image / video / tts) ───────────────


def _video_model_ref_caps(provider: str, model_code: str) -> dict[str, bool]:
    """Reference-image capabilities for a video_gen model.

    Two independent axes today (more axes = more bool fields, default False
    keeps it non-breaking for older entries):
      - ``supports_first_frame`` — i2v: model accepts a single image as
        the literal frame-0 anchor and animates from there.
      - ``supports_style_references`` — soft guidance: model accepts one
        or more images as conditioning hints (style/content/identity).

    Truth lives next to the adapter — when chanjing.py raises
    ``UnsupportedReferenceMode`` for a model, this function must return
    False here, otherwise the UI promises a chip the adapter then rejects.
    """
    if provider == "chanjing":
        # Single source of truth — same constant the chanjing adapter
        # uses to raise ``UnsupportedReferenceMode``. Prevents the UI
        # from offering an i2v chip the adapter would reject.
        from app.adapters.video.chanjing import CHANJING_NO_FIRST_FRAME_MARKERS
        is_text_only = any(t in model_code.lower() for t in CHANJING_NO_FIRST_FRAME_MARKERS)
        if is_text_only:
            return {"supports_first_frame": False, "supports_style_references": False}
        return {
            "supports_first_frame": True,
            # chanjing relay doesn't expose Volcano SD2's reference_images
            # channel yet — the dataclass is still passed through but the
            # adapter drops it (see chanjing.py:1044). Mark False.
            "supports_style_references": False,
            # Doubao-Seedance / Kling on chanjing reject aspect outside
            # [0.5, 2.0] with code=50000. Verified in production logs:
            # ``参考图宽高比 0.19 (1125:5902) 不在模型要求的宽高比范围内 [0.5, 2.0]``.
            # All chanjing i2v models share this limit per the public
            # docs.
            "first_frame_aspect_min": 0.5,
            "first_frame_aspect_max": 2.0,
        }
    if provider == "google":
        # Veo 3.x: image input goes to instance.image (first-frame anchor).
        # No separate reference_images channel exposed.
        # Veo's docs don't publish a hard aspect range — it accepts a
        # wider window than chanjing but extreme aspects (>4:1 or worse)
        # still produce poor results / occasional rejections. Use a
        # generous window that filters only obviously-broken inputs.
        return {
            "supports_first_frame": True,
            "supports_style_references": False,
            "first_frame_aspect_min": 0.25,  # taller than 1:4
            "first_frame_aspect_max": 4.0,   # wider than 4:1
        }
    return {"supports_first_frame": False, "supports_style_references": False}


# What each capability is, what providers + models support it.
# If a provider has this capability, we list its offerings here.
# Label / description values are (zh, en) tuples; callers localize via pick_label().
# Model display suffix tuples keep the (zh, en) story for ByteDance / Kuaishou / etc.
_CAPABILITY_META = {
    "image_gen": {
        "label": ("高清生图", "High-Fidelity Images"),
        "icon": "🖼️",
        "description": (
            "用于封面图、营销配图、商品主视觉生成",
            "For cover images, campaign visuals, and product hero art",
        ),
        "models_by_provider": {
            # Provider-only selection: the backend chooses the concrete
            # model from the configured API key / provider defaults.
            "openai_image": [],
            "async_image": [],
            "chanjing": [],
            "google": [],
        },
    },
    "video_gen": {
        "label": ("品牌短视频", "Brand Video"),
        "icon": "🎬",
        "description": (
            "用于 B-roll 分镜、文生视频、图生视频",
            "For B-roll, text-to-video, and image-to-video",
        ),
        "models_by_provider": {
            "chanjing": [
                # HappyHorse is intentionally first — it's the recommended
                # default model picked up by creations.html's first-available
                # fallback when no explicit MediaCapabilityDefault is set.
                ("happyhorse-1.0-t2v",          ("HappyHorse 1.0 (新 · 推荐)",     "HappyHorse 1.0 (NEW · recommended)")),
                ("Doubao-Seedance-1.0-pro",     ("Seedance 1.0 Pro · 字节",        "Seedance 1.0 Pro · ByteDance")),
                ("doubao-seedance-1.0-lite-i2v",("Seedance 1.0 Lite · 字节",       "Seedance 1.0 Lite · ByteDance")),
                # Chanjing's Kling model_code naming is INCONSISTENT
                # across versions. Verify each new entry against the
                # version-specific doc page before adding — guessing
                # the format produces 50000 "模型不存在" in production.
                #   v2.1  → tx_kling-v2-1-master   (doc: video-kling2.1)
                #   v2.5  → kling2.5               (doc: video-kling2.5)
                ("tx_kling-v2-1-master",        ("Kling v2.1 Master · 快手",       "Kling v2.1 Master · Kuaishou")),
                ("kling2.5",                    ("Kling 2.5 · 快手",               "Kling 2.5 · Kuaishou")),
                ("MiniMax-Hailuo-02",           ("Hailuo 02 · MiniMax",            "Hailuo 02 · MiniMax")),
                ("viduq1",                      ("Vidu Q1",                        "Vidu Q1")),
            ],
            "google": [
                # Gemini API as of 2026-04: only Veo 3.1 series currently available
                # (veo-3-generate-preview shut down 2026-03-09; veo-2 no longer listed)
                ("veo-3.1-generate-preview",      ("Veo 3.1 · Google (推荐)",     "Veo 3.1 · Google (recommended)")),
                ("veo-3.1-lite-generate-preview", ("Veo 3.1 Lite · Google (快)", "Veo 3.1 Lite · Google (fast)")),
            ],
            "seedance": [
                ("seedance-v1", ("Seedance · 通用视频", "Seedance · Generic Video")),
            ],
        },
    },
    "tts": {
        "label": ("语音合成", "Voice Synthesis"),
        "icon": "🔊",
        "description": (
            "选择默认语音合成能力。具体音色可按能力预设或请求参数覆盖。",
            "Choose the default voice synthesis capability. Voice choice can be overridden per preset or request.",
        ),
        # TTS uses voice_id, not model_code. Provider transparently routes to
        # the underlying engine (Cicada / ElevenLabs / ...) based on the voice.
        "models_by_provider": {
            "chanjing": [],  # voices listed dynamically from provider API
            "jogg": [],
            "custom_tts": [],
        },
    },
    "avatar_video": {
        "label": ("数字人口播", "Avatar Video"),
        "icon": "👤",
        "description": (
            "兼容型数字人口播能力，按需启用",
            "Compatibility digital-avatar workflow, enabled only when needed",
        ),
        "models_by_provider": {
            "chanjing": [("avatar-video", ("数字人口播 · 蝉镜", "Avatar Video · Chanjing"))],
            "jogg": [("avatar-video", ("数字人口播 · Jogg", "Avatar Video · Jogg"))],
        },
    },
}


async def get_media_capability_configs(
    db: AsyncSession, language: str = "zh-CN"
) -> MediaCapabilitiesResponse:
    """Build the capability → options mapping based on configured media providers."""
    from app.schemas.setting import pick_label
    from app.application.capability_preset_service import migrate_media_defaults_to_presets
    from app.models.capability_preset import CapabilityPreset

    is_en = (language or "").lower().startswith("en")
    tts_suffix = " (TTS provider)" if is_en else "（TTS 供应商）"
    avatar_suffix = " (avatar workflow)" if is_en else "（数字人口播）"

    # Self-heal mirrors before reading. Any LLMConfig that needs a
    # corresponding ``openai_image`` / ``google`` MPC row gets it now,
    # so the option-builder always sees real rows and the
    # ``media_capability_defaults`` FK never fails on save.
    # Idempotent — both syncs are no-ops when state is already correct.
    await _sync_google_media_mirror(db)
    await _sync_openai_image_mirror(db)
    await migrate_media_defaults_to_presets(db)
    await db.flush()

    # Load active providers
    providers_result = await db.execute(
        select(MediaProviderConfig).where(MediaProviderConfig.is_active.is_(True))
    )
    active_providers = list(providers_result.scalars().all())
    providers_by_name: dict[str, list[MediaProviderConfig]] = {}
    for p in active_providers:
        providers_by_name.setdefault(p.provider_code or p.provider, []).append(p)

    # Load current defaults
    preset_result = await db.execute(
        select(CapabilityPreset).where(
            CapabilityPreset.is_active.is_(True),
            CapabilityPreset.is_default.is_(True),
        )
    )
    preset_defaults: dict[str, CapabilityPreset] = {
        d.capability: d for d in preset_result.scalars().all()
    }
    defaults_result = await db.execute(select(MediaCapabilityDefault))
    defaults: dict[str, MediaCapabilityDefault] = {
        d.capability: d for d in defaults_result.scalars().all()
    }

    # Friendly suffix appended to ghost (unconfigured) options so the
    # dropdown communicates *why* the row is disabled at a glance.
    unconfigured_suffix = " (not configured)" if is_en else "（未配置）"

    capabilities: list[MediaCapabilityConfig] = []
    for cap, meta in _CAPABILITY_META.items():
        options: list[MediaCapabilityOption] = []
        for provider_name, models in meta["models_by_provider"].items():
            configured = providers_by_name.get(provider_name, [])
            if configured:
                for p in configured:
                    provider_code = p.provider_code or p.provider
                    if cap == "tts":
                        # TTS is "pick provider, voice chosen per-use" — label clarifies
                        # this is a provider choice, not a model or voice selection
                        options.append(MediaCapabilityOption(
                            provider_config_id=str(p.id),
                            provider=provider_code,
                            provider_label=p.label,
                            model_code=None,
                            voice_id=None,
                            display_label=f"{p.label}{tts_suffix}",
                        ))
                    elif cap == "image_gen":
                        options.append(MediaCapabilityOption(
                            provider_config_id=str(p.id),
                            provider=provider_code,
                            provider_label=p.label,
                            model_code=None,
                            voice_id=None,
                            display_label=p.label,
                        ))
                    elif cap == "avatar_video":
                        options.append(MediaCapabilityOption(
                            provider_config_id=str(p.id),
                            provider=provider_code,
                            provider_label=p.label,
                            model_code="avatar-video",
                            voice_id=None,
                            display_label=f"{p.label}{avatar_suffix}",
                        ))
                    else:
                        for code, title in models:
                            ref_caps = _video_model_ref_caps(provider_code, code) if cap == "video_gen" else {}
                            options.append(MediaCapabilityOption(
                                provider_config_id=str(p.id),
                                provider=provider_code,
                                provider_label=p.label,
                                model_code=code,
                                voice_id=None,
                                display_label=pick_label(title, language),
                                **ref_caps,
                            ))
            else:
                # No credential row for this provider — emit ghost options so
                # users see the model exists but can't pick it. The UI must
                # render these disabled.
                if cap == "tts":
                    options.append(MediaCapabilityOption(
                        provider_config_id="",
                        provider=provider_name,
                        provider_label=provider_name,
                        model_code=None,
                        voice_id=None,
                        display_label=f"{provider_name}{tts_suffix}{unconfigured_suffix}",
                        available=False,
                    ))
                elif cap == "image_gen":
                    options.append(MediaCapabilityOption(
                        provider_config_id="",
                        provider=provider_name,
                        provider_label=provider_name,
                        model_code=None,
                        voice_id=None,
                        display_label=provider_name + unconfigured_suffix,
                        available=False,
                    ))
                elif cap == "avatar_video":
                    options.append(MediaCapabilityOption(
                        provider_config_id="",
                        provider=provider_name,
                        provider_label=provider_name,
                        model_code="avatar-video",
                        voice_id=None,
                        display_label=provider_name + avatar_suffix + unconfigured_suffix,
                        available=False,
                    ))
                else:
                    for code, title in models:
                        ref_caps = _video_model_ref_caps(provider_name, code) if cap == "video_gen" else {}
                        options.append(MediaCapabilityOption(
                            provider_config_id="",
                            provider=provider_name,
                            provider_label=provider_name,
                            model_code=code,
                            voice_id=None,
                            display_label=pick_label(title, language) + unconfigured_suffix,
                            available=False,
                            **ref_caps,
                        ))

        d = defaults.get(cap)
        preset = preset_defaults.get(cap)
        capabilities.append(MediaCapabilityConfig(
            capability=cap,
            label=pick_label(meta["label"], language),
            icon=meta["icon"],
            description=pick_label(meta["description"], language),
            current_provider_config_id=(
                str(preset.provider_config_id) if preset and preset.provider_config_id
                else (str(d.provider_config_id) if d and d.provider_config_id else None)
            ),
            current_model_code=(None if cap == "image_gen" else (preset.model_code if preset else (d.model_code if d else None))),
            current_voice_id=(preset.voice_id if preset else (d.voice_id if d else None)),
            options=options,
        ))
    return MediaCapabilitiesResponse(capabilities=capabilities)


async def update_media_capability_configs(
    db: AsyncSession, data: MediaCapabilitiesUpdateRequest, language: str = "zh-CN"
) -> MediaCapabilitiesResponse:
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from app.application.capability_preset_service import migrate_media_defaults_to_presets
    from app.models.capability_preset import CapabilityPreset

    await migrate_media_defaults_to_presets(db)

    for upd in data.updates:
        provider_id = uuid.UUID(upd.provider_config_id) if upd.provider_config_id else None
        stmt = (
            pg_insert(MediaCapabilityDefault)
            .values(
                capability=upd.capability,
                provider_config_id=provider_id,
                model_code=upd.model_code,
                voice_id=upd.voice_id,
            )
            .on_conflict_do_update(
                index_elements=["capability"],
                set_={
                    "provider_config_id": provider_id,
                    "model_code": upd.model_code,
                    "voice_id": upd.voice_id,
                },
            )
        )
        await db.execute(stmt)
        existing_preset = (
            await db.execute(
                select(CapabilityPreset).where(
                    CapabilityPreset.capability == upd.capability,
                    CapabilityPreset.is_default.is_(True),
                )
            )
        ).scalar_one_or_none()
        if existing_preset:
            existing_preset.provider_config_id = provider_id
            existing_preset.model_code = upd.model_code
            existing_preset.voice_id = upd.voice_id
        else:
            db.add(
                CapabilityPreset(
                    capability=upd.capability,
                    preset_name=f"default-{upd.capability}",
                    provider_config_id=provider_id,
                    model_code=upd.model_code,
                    voice_id=upd.voice_id,
                    is_default=True,
                )
            )
    await db.commit()
    return await get_media_capability_configs(db, language=language)


async def get_llm_config_for_scene(
    db: AsyncSession, scene_key: str, model_type: str = "text_llm"
) -> ResolvedLLMConfig | None:
    """Return the scene-bound LLM config with the scene's model override applied.

    Two kinds of user choice stack here:
      1. endpoint choice — `model_scene_configs.config_id` → picks url+key+default
      2. model choice    — `model_scene_configs.model_name` → overrides which
         model on that endpoint to invoke (for aggregator proxies serving
         many models under one key)

    For the governed ``oransim_prediction`` scene, an explicit reference is
    never authority to bypass lifecycle policy: missing, inactive, or
    unapproved configs fail closed and do not fall back to another provider.
    Other legacy scenes retain their existing selection semantics.

    The return value is detached from SQLAlchemy identity tracking. Applying a
    scene override to a live ``LLMConfig`` instance would mark the global
    default model dirty and a later, unrelated commit could persist it.
    """
    import logging
    _log = logging.getLogger(__name__)

    result = await db.execute(
        select(ModelSceneConfig).where(
            ModelSceneConfig.scene_key == scene_key,
            ModelSceneConfig.model_type == model_type,
        )
    )
    row = result.scalar_one_or_none()
    if not row or not row.config_id:
        # A prediction provider is valid only through the explicit
        # Workspace -> global scene -> approved active credential chain.
        # Never select an unrelated active credential when the scene binding
        # is missing; callers must fail closed with the stable 422 contract.
        return None
    config_result = await db.execute(
        select(LLMConfig).where(LLMConfig.id == row.config_id)
    )
    cfg = config_result.scalar_one_or_none()
    if cfg is None or (
        scene_key == "oransim_prediction" and (not cfg.is_active or not cfg.is_approved)
    ):
        return None
    resolved_model = row.model_name or cfg.model_name
    return ResolvedLLMConfig(
        id=cfg.id,
        label=cfg.label,
        provider=cfg.provider,
        api_key=_decrypt_llm_api_key(cfg.api_key),
        base_url=cfg.base_url,
        model_name=resolved_model,
        is_active=cfg.is_active,
        is_approved=cfg.is_approved,
        source="global_scene_default",
    )


async def get_active_llm_config(db: AsyncSession) -> LLMConfig | None:
    result = await db.execute(
        select(LLMConfig).where(LLMConfig.is_active == True, LLMConfig.is_approved == True)  # noqa: E712
    )
    return result.scalar_one_or_none()


async def resolve_asset_vision_config(db: AsyncSession, workspace_id: uuid.UUID) -> ResolvedLLMConfig:
    """Resolve only the explicit scene and current Workspace grant."""
    config = await get_llm_config_for_scene(db, "asset_tagging", "vision_llm")
    if not config or not config.is_active or not config.is_approved or not config.model_name or not config.base_url:
        raise HTTPException(422, "VISION_SCENE_UNAVAILABLE")
    await assert_provider_authorized(db, provider_kind="llm", provider_config_id=config.id,
                                     workspace_id=workspace_id, capability="vision_llm")
    return config


def _provider_unavailable(provider_config_id: object) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": PREDICTION_PROVIDER_UNAVAILABLE_ERROR_CODE,
            "message": "当前人格仿真 Provider 不可用",
            "provider_config_id": str(provider_config_id),
        },
    )


async def _get_approved_provider(
    db: AsyncSession,
    provider_config_id: object,
    provider_model: str | None = None,
    *,
    source: str = "workspace_override",
    workspace_id: uuid.UUID | None = None,
) -> ResolvedLLMConfig:
    try:
        config_id = uuid.UUID(str(provider_config_id))
    except (TypeError, ValueError) as exc:
        raise _provider_unavailable(provider_config_id) from exc
    config = await db.get(LLMConfig, config_id)
    if config is None or not config.is_active or not config.is_approved:
        raise _provider_unavailable(provider_config_id)
    if workspace_id is not None:
        await assert_provider_authorized(
            db,
            provider_kind="llm",
            provider_config_id=config.id,
            workspace_id=workspace_id,
            capability="text_llm",
        )
    return ResolvedLLMConfig(
        id=config.id,
        label=config.label,
        provider=config.provider,
        api_key=_decrypt_llm_api_key(config.api_key),
        base_url=config.base_url,
        model_name=provider_model or config.model_name,
        is_active=config.is_active,
        is_approved=config.is_approved,
        source=source,
    )


async def resolve_prediction_llm_config(
    db: AsyncSession,
    workspace_id: uuid.UUID,
) -> ResolvedLLMConfig | None:
    """Resolve only the approved global scene/provider pool for Persona."""

    settings = await get_workspace_prediction_settings(db, workspace_id)
    override = settings.override
    if override is not None:
        if isinstance(override, dict):
            override_has_provider = "provider_config_id" in override
            provider_config_id = override.get("provider_config_id")
            provider_model = override.get("provider_model")
        else:
            fields_set = getattr(override, "model_fields_set", set())
            override_has_provider = "provider_config_id" in fields_set
            provider_config_id = getattr(override, "provider_config_id", None)
            provider_model = getattr(override, "provider_model", None)
        if override_has_provider:
            # An explicitly supplied empty/invalid reference is still an
            # override and must fail closed instead of inheriting another
            # global credential.
            return await _get_approved_provider(
                db,
                provider_config_id,
                provider_model,
                source="workspace_override",
                workspace_id=workspace_id,
            )
    scene_config = await get_llm_config_for_scene(db, "oransim_prediction", "text_llm")
    # The prediction scene is the only global provider source. A missing,
    # inactive, or unapproved scene binding must fail closed; do not silently
    # substitute the unrelated active credential used by other scenes.
    if scene_config is None:
        # Persona callers require a usable, governed provider.  Returning
        # ``None`` here would defer the error to the HTTP adapter and lose
        # the stable configuration-failure contract; fail closed at the
        # resolver boundary instead.
        raise _provider_unavailable(None)
    await assert_provider_authorized(
        db,
        provider_kind="llm",
        provider_config_id=scene_config.id,
        workspace_id=workspace_id,
        capability="text_llm",
    )
    if override is not None:
        provider_model = (
            override.get("provider_model")
            if isinstance(override, dict)
            else getattr(override, "provider_model", None)
        )
        if provider_model:
            return ResolvedLLMConfig(
                id=scene_config.id,
                label=scene_config.label,
                provider=scene_config.provider,
                api_key=scene_config.api_key,
                base_url=scene_config.base_url,
                model_name=str(provider_model).strip(),
                is_active=scene_config.is_active,
                is_approved=scene_config.is_approved,
                source="workspace_override",
            )
    return scene_config


# In-memory cache for per-endpoint model lists.
# Key: str(config_id); Value: (models list, timestamp).
# TTL of 5 minutes balances "pick up new models fairly quickly" against
# "don't hammer /v1/models on every settings page load".
_endpoint_models_cache: dict[str, tuple[list[str], float]] = {}
_ENDPOINT_MODELS_TTL = 300.0  # seconds


async def get_endpoint_models(db: AsyncSession, config_id: str) -> list[str]:
    """Return available models for a saved endpoint.

    5-minute TTL cache. On upstream failure falls back to the stale cache
    (last-known-good) or, as final fallback, [cfg.model_name] so the UI
    always has at least the endpoint's default to show.
    """
    import time
    import uuid as _uuid
    cache_key = str(config_id)
    now = time.time()
    cached = _endpoint_models_cache.get(cache_key)
    if cached and (now - cached[1] < _ENDPOINT_MODELS_TTL):
        return cached[0]

    cfg = await db.get(LLMConfig, _uuid.UUID(cache_key))
    if cfg is None:
        raise HTTPException(status_code=404, detail="LLM config not found")

    try:
        models, _rec = await fetch_llm_models(
            decrypt_secret(cfg.api_key),
            cfg.base_url,
            cfg.provider,
            policy=await load_llm_model_catalog_policy(db),
        )
        _endpoint_models_cache[cache_key] = (models, now)
        return models
    except HTTPException:
        # A saved model must not turn an upstream 400/404 into a successful
        # fallback list. The settings page can still show the saved model as
        # the current selection, while the API truthfully reports that the
        # endpoint catalogue is unavailable.
        raise
    except Exception as exc:
        if cached:
            return cached[0]
        raise HTTPException(
            status_code=503,
            detail=safe_business_error(exc, fallback="模型列表暂时无法读取，请稍后重试。"),
        ) from exc


# Provider model catalogues are operator data, never code: which models exist,
# which one to recommend, and which families are not chat models all change
# without this file changing. They live in ``system_settings`` under the keys
# below (JSONB, no migration needed) and are loaded per request through
# ``load_llm_model_catalog_policy``. With nothing configured the code holds no
# opinion: no recommendation preference, no fallback catalogue, no filtering.
SETTING_KEY_MODEL_RECOMMENDATION_RULES = "llm.model_recommendation_rules"
SETTING_KEY_STATIC_MODEL_FALLBACKS = "llm.static_model_fallbacks"
SETTING_KEY_NON_CHAT_MODEL_PREFIXES = "llm.non_chat_model_prefixes"
SETTING_KEY_IMAGE_MODEL_PREFIXES = "llm.image_model_prefixes"

# ``(match_kind, pattern)`` evaluated in order, first hit wins.
_MATCH_KINDS = {"prefix", "contains", "exact"}


@dataclass(frozen=True)
class LlmModelCatalogPolicy:
    """Operator-supplied model catalogue policy for one request."""

    recommendation_rules: dict[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)
    static_fallbacks: dict[str, list[str]] = field(default_factory=dict)
    non_chat_prefixes: tuple[str, ...] = ()
    image_model_prefixes: tuple[str, ...] = ()


EMPTY_MODEL_CATALOG_POLICY = LlmModelCatalogPolicy()


def _clean_recommendation_rules(value: Any) -> dict[str, tuple[tuple[str, str], ...]]:
    rules: dict[str, tuple[tuple[str, str], ...]] = {}
    if not isinstance(value, dict):
        return rules
    for provider, entries in value.items():
        if not isinstance(entries, list):
            continue
        cleaned = tuple(
            (str(entry[0]), str(entry[1]))
            for entry in entries
            if isinstance(entry, (list, tuple))
            and len(entry) == 2
            and str(entry[0]) in _MATCH_KINDS
            and str(entry[1])
        )
        if cleaned:
            rules[str(provider)] = cleaned
    return rules


def _clean_static_fallbacks(value: Any) -> dict[str, list[str]]:
    fallbacks: dict[str, list[str]] = {}
    if not isinstance(value, dict):
        return fallbacks
    for provider, models in value.items():
        if not isinstance(models, list):
            continue
        cleaned = [str(model) for model in models if str(model).strip()]
        if cleaned:
            fallbacks[str(provider)] = cleaned
    return fallbacks


def _clean_prefixes(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(str(prefix) for prefix in value if str(prefix).strip())


async def load_llm_model_catalog_policy(db: AsyncSession) -> LlmModelCatalogPolicy:
    """Read the operator's model catalogue policy from ``system_settings``.

    Model identifiers entered here are expected to come from the provider's own
    model listing (the same list ``POST /settings/llm/fetch-models`` returns),
    not from guesswork. Absent or malformed entries are ignored rather than
    replaced with a built-in guess.
    """
    keys = (
        SETTING_KEY_MODEL_RECOMMENDATION_RULES,
        SETTING_KEY_STATIC_MODEL_FALLBACKS,
        SETTING_KEY_NON_CHAT_MODEL_PREFIXES,
        SETTING_KEY_IMAGE_MODEL_PREFIXES,
    )
    from app.models.system_setting import SystemSetting

    rows = (
        await db.execute(select(SystemSetting).where(SystemSetting.key.in_(keys)))
    ).scalars().all()
    by_key = {row.key: row.value for row in rows}

    malformed: list[str] = []
    for key in keys:
        if key in by_key and not isinstance(by_key[key], (dict, list)):
            malformed.append(key)
    if malformed:
        logger.warning("Ignoring model catalogue settings with unexpected shape: %s", ", ".join(malformed))

    return LlmModelCatalogPolicy(
        recommendation_rules=_clean_recommendation_rules(
            by_key.get(SETTING_KEY_MODEL_RECOMMENDATION_RULES)
        ),
        static_fallbacks=_clean_static_fallbacks(
            by_key.get(SETTING_KEY_STATIC_MODEL_FALLBACKS)
        ),
        non_chat_prefixes=_clean_prefixes(
            by_key.get(SETTING_KEY_NON_CHAT_MODEL_PREFIXES)
        ),
        image_model_prefixes=_clean_prefixes(
            by_key.get(SETTING_KEY_IMAGE_MODEL_PREFIXES)
        ),
    )


def _matches_pattern(model_id: str, kind: str, pattern: str) -> bool:
    if kind == "prefix":
        return model_id.startswith(pattern)
    if kind == "contains":
        return pattern in model_id
    return model_id == pattern


def _pick_recommended(
    model_ids: list[str],
    provider: str,
    rules: Mapping[str, tuple[tuple[str, str], ...]] | None = None,
) -> str:
    if not model_ids:
        return ""
    for kind, pattern in (rules or {}).get(provider, ()):
        for model_id in model_ids:
            if _matches_pattern(model_id, kind, pattern):
                return model_id
    return model_ids[0]


# Provider model catalogues live in ``system_settings`` (see
# ``load_llm_model_catalog_policy``); nothing is shipped in code.

def _normalize_model_token(model_name: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", "", (model_name or "").lower())


def _suggest_model_name(model_name: str, available_models: list[str]) -> str | None:
    target = _normalize_model_token(model_name)
    if not target:
        return None
    for candidate in available_models:
        if _normalize_model_token(candidate) == target:
            return candidate
    return None


def _is_image_model_name(model_name: str, prefixes: tuple[str, ...] = ()) -> bool:
    """Whether a model id is a known image-generation model.

    The families are operator-declared (``llm.image_model_prefixes``): a
    deployment that serves image models under other names declares them, and
    with nothing declared this returns False so the caller probes every model
    instead of silently skipping one.
    """
    low = (model_name or "").lower()
    return any(low.startswith(prefix.lower()) for prefix in prefixes)


def _openai_models_urls(base_url: str) -> list[str]:
    base = (base_url or "").rstrip("/")
    if not base:
        return []
    urls: list[str] = []
    if base.endswith("/v1"):
        urls.append(f"{base}/models")
    else:
        urls.append(f"{base}/v1/models")
        urls.append(f"{base}/models")
    # preserve order, drop duplicates
    deduped: list[str] = []
    for url in urls:
        if url not in deduped:
            deduped.append(url)
    return deduped


def _extract_openai_model_ids(payload: object) -> list[str]:
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, list):
            model_ids: list[str] = []
            for item in data:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    model_ids.append(item["id"])
                elif isinstance(item, str):
                    model_ids.append(item)
            return model_ids
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, str)]
    return []


async def _fetch_openai_compatible_model_ids(api_key: str, base_url: str) -> list[str]:
    import httpx

    last_error: Exception | None = None
    for url in _openai_models_urls(base_url):
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    url,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Accept": "application/json",
                    },
                )
            resp.raise_for_status()
            try:
                payload = resp.json()
            except Exception as exc:
                raise ValueError(
                    f"Non-JSON /models response from {url} (content-type: {resp.headers.get('content-type', 'unknown')})"
                ) from exc
            model_ids = _extract_openai_model_ids(payload)
            if model_ids:
                return model_ids
            raise ValueError(f"Empty or unsupported /models payload from {url}")
        except Exception as exc:
            last_error = exc
            continue
    if last_error:
        raise last_error
    raise ValueError("No candidate /models URL could be constructed")


async def fetch_llm_models(
    api_key: str,
    base_url: str,
    provider: str,
    *,
    policy: LlmModelCatalogPolicy | None = None,
) -> tuple[list[str], str]:
    """Returns (model_ids, recommended_id). Raises HTTPException on failure.

    Design note: aggregator proxies (OneAPI / NewAPI / LiteLLM / enterprise
    OpenAI-compatible gateways) commonly serve Claude / Gemini / Qwen / DeepSeek
    / Llama under a single endpoint. We therefore do NOT hard-filter by model
    family prefix — instead we remove the operator-declared non-chat families
    (embedding / TTS / whisper / image-gen) and return everything else. Users
    connected to real OpenAI still get a clean chat-only list; users on
    aggregators see the full catalogue.

    Catalogue policy (recommendation order, fallback lists, non-chat families)
    comes from ``system_settings`` via ``load_llm_model_catalog_policy``. When
    nothing is configured the code holds no opinion: no filtering, no invented
    fallback list, and the provider's own first model as the recommendation.
    """
    policy = policy or EMPTY_MODEL_CATALOG_POLICY
    _ensure_credential(api_key, provider)
    try:
        # MiniMax has no introspection endpoint — the operator must declare the
        # catalogue; this code never ships one.
        if provider == "minimax":
            model_ids = list(policy.static_fallbacks.get("minimax", []))
            if not model_ids:
                raise HTTPException(
                    status_code=503,
                    detail="MiniMax 模型目录未配置：请在系统设置中登记可用模型",
                )
            return model_ids, _pick_recommended(model_ids, provider, policy.recommendation_rules)

        if provider == "anthropic":
            import httpx
            # Try /models first so that aggregators returning their actual
            # inventory are respected. Fall back to the operator-declared list
            # only if the endpoint is missing or unreachable.
            try:
                url = f"{base_url.rstrip('/')}/models"
                async with httpx.AsyncClient() as client:
                    resp = await client.get(
                        url,
                        headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                        timeout=15,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    model_ids = [m["id"] for m in data.get("data", [])]
                    if not model_ids:
                        raise ValueError("empty model list")
            except Exception:
                model_ids = list(policy.static_fallbacks.get("anthropic", []))
                if not model_ids:
                    raise HTTPException(
                        status_code=503,
                        detail="该 Anthropic 端点未提供模型列表，且未配置回退目录",
                    )
        elif provider == "gemini":
            # Gemini's OpenAI-compatibility layer does not expose /models list.
            # Use Gemini's native /v1beta/models endpoint instead — reconstruct
            # it from whatever base_url the user gave (handles both
            # https://generativelanguage.googleapis.com/v1beta and .../v1beta/openai).
            import httpx
            base = base_url.rstrip('/')
            if base.endswith('/openai'):
                base = base[:-len('/openai')]
            if not base.endswith('/v1beta'):
                base = "https://generativelanguage.googleapis.com/v1beta"
            url = f"{base}/models"
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    url,
                    params={"key": api_key},
                    timeout=15,
                )
                resp.raise_for_status()
                data = resp.json()
                # Response: {"models": [{"name": "models/gemini-2.0-flash", "supportedGenerationMethods": [...], ...}]}
                all_models = data.get("models", [])
                # Filter to models that support text generation via generateContent
                chat_models = [
                    m for m in all_models
                    if "generateContent" in (m.get("supportedGenerationMethods") or [])
                ]
                model_ids = [m["name"].removeprefix("models/") for m in chat_models]
        else:
            model_ids = await _fetch_openai_compatible_model_ids(api_key, base_url)

            # Operator-declared non-chat families only; nothing is filtered
            # unless the deployment says so.
            if policy.non_chat_prefixes:
                model_ids = [
                    m for m in model_ids
                    if not any(m.startswith(p) for p in policy.non_chat_prefixes)
                ]

        if not model_ids:
            raise HTTPException(status_code=422, detail="No available models found")

        recommended = _pick_recommended(model_ids, provider, policy.recommendation_rules)
        return model_ids, recommended
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=safe_business_error(e, fallback="模型服务连接检查未完成，请检查 Endpoint 和凭证后重试。"),
        ) from e


async def validate_llm_connection(
    api_key: str,
    base_url: str,
    model_name: str,
    provider: str = "custom",
    *,
    policy: LlmModelCatalogPolicy | None = None,
) -> None:
    """Validates LLM connection. Raises HTTPException with detail on failure."""
    _ensure_credential(api_key, provider)
    try:
        if provider == "anthropic":
            import httpx
            url = f"{base_url.rstrip('/')}/v1/messages"
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    url,
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": model_name,
                        "max_tokens": 5,
                        "messages": [{"role": "user", "content": "Hi"}],
                    },
                    timeout=15,
                )
                resp.raise_for_status()
                data = resp.json()
                if not data.get("content"):
                    raise HTTPException(status_code=400, detail="Empty response from API, please check the model name")
        else:
            available_models, _ = await fetch_llm_models(api_key, base_url, provider, policy=policy)
            if model_name not in available_models:
                suggestion = _suggest_model_name(model_name, available_models)
                if suggestion:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Model '{model_name}' not found. Did you mean '{suggestion}'?",
                    )
                raise HTTPException(
                    status_code=400,
                    detail=f"Model '{model_name}' not found in /models list",
                )
            if _is_image_model_name(
                model_name, (policy or EMPTY_MODEL_CATALOG_POLICY).image_model_prefixes
            ):
                return
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=api_key, base_url=base_url)
            response = await client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": "Hi"}],
                max_tokens=5,
            )
            if not response.choices:
                raise HTTPException(status_code=400, detail="Empty response from API, please check the model name")
    except HTTPException:
        raise
    except Exception as e:
        logger.warning("validate_llm_connection failed [provider=%s model=%s]", provider, model_name)
        raise HTTPException(
            status_code=400,
            detail=safe_business_error(e, fallback="模型服务连接检查未完成，请检查 Endpoint、模型和凭证后重试。"),
        ) from e


# ── Oransim Settings ─────────────────────────────────────────────────

ORANSIM_SETTINGS_KEY = "oransim"


async def get_oransim_config(db: AsyncSession) -> dict:
    """Read Oransim engine config from system_settings."""
    from app.models.system_setting import SystemSetting
    from app.schemas.setting import ORANSIM_DEFAULT_CONFIG

    result = await db.execute(
        select(SystemSetting).where(SystemSetting.key == ORANSIM_SETTINGS_KEY)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return dict(ORANSIM_DEFAULT_CONFIG)
    return dict(row.value or ORANSIM_DEFAULT_CONFIG)


async def update_oransim_config(db: AsyncSession, updates: dict) -> dict:
    """Merge updates into Oransim engine config."""
    from app.models.system_setting import SystemSetting
    from app.schemas.setting import ORANSIM_DEFAULT_CONFIG

    result = await db.execute(
        select(SystemSetting).where(SystemSetting.key == ORANSIM_SETTINGS_KEY)
    )
    row = result.scalar_one_or_none()
    current = dict(row.value) if row and row.value else dict(ORANSIM_DEFAULT_CONFIG)

    for k, v in updates.items():
        if v is not None:
            current[k] = v

    if row is None:
        row = SystemSetting(key=ORANSIM_SETTINGS_KEY, value=current)
        db.add(row)
    else:
        row.value = current

    await db.flush()
    return current


async def get_oransim_env(db: AsyncSession) -> dict:
    """Build env-var projection of Oransim config + resolved LLM provider."""
    config = await get_oransim_config(db)
    env = {
        "LLM_MODE": config.get("llm_mode", "api"),
        "SOUL_POOL_N": config.get("soul_pool_size", 100),
        "POP_SIZE": config.get("pop_size", 10000),
        "LLM_BASE_URL": "",
        "LLM_API_KEY": "未配置",
        "LLM_MODEL": "",
    }
    llm_config_id = config.get("llm_config_id")
    if llm_config_id:
        try:
            from app.models.llm_config import LLMConfig

            result = await db.execute(
                select(LLMConfig).where(LLMConfig.id == uuid.UUID(str(llm_config_id)))
            )
            llm = result.scalar_one_or_none()
            if llm:
                env["LLM_BASE_URL"] = safe_endpoint_url(llm.base_url)
                env["LLM_API_KEY"] = "已配置" if decrypt_secret(llm.api_key) else "未配置"
                env["LLM_MODEL"] = llm.model_name or ""
        except Exception:
            logger.warning("Failed to resolve Oransim LLM config %s", llm_config_id)
    return env


# ── Prediction settings v1 (business contract) ─────────────────────────────

PREDICTION_DEFAULTS_KEY = "prediction.defaults.v1"
PREDICTION_WORKSPACE_KEY_PREFIX = "prediction.workspace.v1:"
LEGACY_ORANSIM_SETTINGS_KEY = ORANSIM_SETTINGS_KEY
LEGACY_STORED_PREDICTION_PROFILE = "oransim_legacy_hawkes"
_PREDICTION_WORKSPACE_UPDATE_FIELDS = frozenset(
    {
        "persona_ai_enabled",
        "prediction_profile",
        "provider_config_id",
        "provider_model",
    }
)


def _prediction_workspace_key(workspace_id: uuid.UUID) -> str:
    return f"{PREDICTION_WORKSPACE_KEY_PREFIX}{workspace_id}"


def _prediction_update_payload(
    updates: PredictionSettingsUpdate | dict,
) -> dict:
    payload = (
        updates.model_dump(exclude_none=True)
        if isinstance(updates, PredictionSettingsUpdate)
        else dict(updates)
    )
    forbidden = sorted(set(payload) - _PREDICTION_WORKSPACE_UPDATE_FIELDS)
    if forbidden:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "CONTENT_PREDICTION_SETTINGS_FIELD_FORBIDDEN",
                "message": "Workspace prediction settings contain forbidden fields",
                "fields": forbidden,
            },
        )
    return payload


def _unsupported_prediction_profile(value: object) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE,
            "message": "Unsupported prediction profile",
            "value": str(value),
            "allowed": list(APPROVED_PREDICTION_PROFILES),
        },
    )


def validate_prediction_profile(value: object) -> str:
    normalized = value.value if isinstance(value, PredictionProfile) else str(value)
    if normalized not in APPROVED_PREDICTION_PROFILES:
        raise _unsupported_prediction_profile(value)
    return normalized


def _normalize_prediction_values(raw: dict | None) -> dict:
    values = dict(PREDICTION_SETTINGS_DEFAULTS)
    if raw:
        if "persona_ai_enabled" in raw and raw["persona_ai_enabled"] is not None:
            values["persona_ai_enabled"] = bool(raw["persona_ai_enabled"])
        if "prediction_profile" in raw and raw["prediction_profile"] is not None:
            stored_profile = raw["prediction_profile"]
            if stored_profile == LEGACY_STORED_PREDICTION_PROFILE:
                stored_profile = PREDICTION_PROFILE_DEFAULT.value
            values["prediction_profile"] = validate_prediction_profile(stored_profile)
        if raw.get("provider_config_id") is not None:
            values["provider_config_id"] = str(raw["provider_config_id"])
        if raw.get("provider_model") is not None:
            values["provider_model"] = str(raw["provider_model"])
    return values


def _normalize_prediction_override(raw: dict | None) -> dict:
    values: dict = {}
    if not raw:
        return values
    if "persona_ai_enabled" in raw and raw["persona_ai_enabled"] is not None:
        values["persona_ai_enabled"] = bool(raw["persona_ai_enabled"])
    if "prediction_profile" in raw and raw["prediction_profile"] is not None:
        stored_profile = raw["prediction_profile"]
        if stored_profile == LEGACY_STORED_PREDICTION_PROFILE:
            stored_profile = PREDICTION_PROFILE_DEFAULT.value
        values["prediction_profile"] = validate_prediction_profile(stored_profile)
    if "provider_config_id" in raw and raw["provider_config_id"] is not None:
        # Preserve explicitly supplied empty/invalid references so the
        # resolver can fail closed instead of treating them as inheritance.
        values["provider_config_id"] = str(raw["provider_config_id"]).strip()
    if raw.get("provider_model") is not None:
        values["provider_model"] = str(raw["provider_model"])
    return values


async def _read_system_setting(db: AsyncSession, key: str):
    from app.models.system_setting import SystemSetting

    result = await db.execute(select(SystemSetting).where(SystemSetting.key == key))
    return result.scalar_one_or_none()


async def _legacy_prediction_state(db: AsyncSession) -> tuple[dict, dict[str, dict]]:
    """Read legacy Oransim values without exposing them through a DTO.

    This is a read-through migration bridge. It is removed only after all
    callers use prediction settings v1 and the explicit migration job has
    copied the values into v1 keys.
    """

    row = await _read_system_setting(db, LEGACY_ORANSIM_SETTINGS_KEY)
    legacy = dict(getattr(row, "value", None) or {}) if row else {}
    legacy_profile = legacy.get("prediction_profile", PREDICTION_PROFILE_DEFAULT.value)
    # Stored legacy state is migrated to the approved fast route. This is a
    # one-way read-through migration, not a product-selectable fallback.
    if legacy_profile == LEGACY_STORED_PREDICTION_PROFILE:
        legacy_profile = PREDICTION_PROFILE_DEFAULT.value
    defaults = _normalize_prediction_values(
        {
            "persona_ai_enabled": legacy.get("persona_ai_enabled", legacy.get("use_llm", False)),
            "prediction_profile": legacy_profile,
        }
    )
    overrides: dict[str, dict] = {}
    for workspace_id, enabled in (legacy.get("use_llm_per_workspace") or {}).items():
        try:
            uuid.UUID(str(workspace_id))
        except (TypeError, ValueError):
            logger.warning("Ignoring invalid legacy prediction workspace key")
            continue
        overrides[str(workspace_id)] = {"persona_ai_enabled": bool(enabled)}
    return defaults, overrides


def _prediction_response(
    values: dict,
    *,
    source: str,
    override: dict | None = None,
    effective_provider: PredictionProviderMetadata | None = None,
) -> PredictionSettingsResponse:
    effective = PredictionSettingsValues(**_normalize_prediction_values(values))
    return PredictionSettingsResponse(
        **effective.model_dump(),
        effective=effective,
        source=source,
        override=PredictionSettingsUpdate(**override) if override is not None else None,
        effective_provider=effective_provider,
    )


def _safe_prediction_provider_metadata(
    resolved: ResolvedLLMConfig | None,
) -> PredictionProviderMetadata | None:
    if resolved is None:
        return None
    return PredictionProviderMetadata(
        config_id=str(resolved.id),
        provider=resolved.provider,
        model=resolved.model_name,
        source=resolved.source,
    )


async def _global_prediction_provider_state(
    db: AsyncSession,
) -> tuple[dict[str, str], PredictionProviderMetadata | None]:
    resolved = await get_llm_config_for_scene(db, "oransim_prediction", "text_llm")
    if resolved is None:
        return {}, None
    return (
        {
            "provider_config_id": str(resolved.id),
            "provider_model": resolved.model_name,
        },
        _safe_prediction_provider_metadata(resolved),
    )


async def get_prediction_defaults(db: AsyncSession) -> PredictionSettingsResponse:
    row = await _read_system_setting(db, PREDICTION_DEFAULTS_KEY)
    if row is None:
        values, _ = await _legacy_prediction_state(db)
    else:
        values = _normalize_prediction_values(row.value)
    provider_values, provider_metadata = await _global_prediction_provider_state(db)
    values.update(provider_values)
    return _prediction_response(
        values,
        source="global_default",
        effective_provider=provider_metadata,
    )


async def update_prediction_defaults(
    db: AsyncSession,
    updates: PredictionSettingsUpdate | dict,
) -> PredictionSettingsResponse:
    from app.models.system_setting import SystemSetting

    payload = _prediction_update_payload(updates)
    if "provider_config_id" in payload or "provider_model" in payload:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "CONTENT_PREDICTION_PROVIDER_SCOPE_INVALID",
                "message": "Provider 只能通过全局场景或 Workspace 安全引用维护",
            },
        )
    if "prediction_profile" in payload:
        payload["prediction_profile"] = validate_prediction_profile(payload["prediction_profile"])
    existing = await _read_system_setting(db, PREDICTION_DEFAULTS_KEY)
    current = _normalize_prediction_values(existing.value if existing else None)
    current.update(payload)
    current = _normalize_prediction_values(current)
    if existing is None:
        db.add(SystemSetting(key=PREDICTION_DEFAULTS_KEY, value=current))
    else:
        existing.value = current
    await db.flush()
    response_values = dict(current)
    provider_values, provider_metadata = await _global_prediction_provider_state(db)
    response_values.update(provider_values)
    return _prediction_response(
        response_values,
        source="global_default",
        effective_provider=provider_metadata,
    )


async def get_workspace_prediction_settings(
    db: AsyncSession,
    workspace_id: uuid.UUID,
) -> PredictionSettingsResponse:
    defaults_row = await _read_system_setting(db, PREDICTION_DEFAULTS_KEY)
    if defaults_row is None:
        _legacy_defaults, legacy_overrides = await _legacy_prediction_state(db)
    else:
        # A legacy test/runtime adapter may return an empty sentinel row for
        # an unknown key. Treat it as the frozen defaults and avoid querying
        # old settings a second time.
        legacy_overrides = {}
    defaults_response = await get_prediction_defaults(db)
    if defaults_row is not None and not getattr(defaults_row, "value", None):
        return defaults_response
    row = await _read_system_setting(db, _prediction_workspace_key(workspace_id))
    override = dict(getattr(row, "value", None) or {}) if row else None
    if override is None:
        override = legacy_overrides.get(str(workspace_id))
    if not override:
        return defaults_response
    effective = dict(defaults_response.effective.model_dump())
    normalized_override = _normalize_prediction_override(override)
    effective.update(normalized_override)
    effective_provider = defaults_response.effective_provider
    if "provider_config_id" in normalized_override:
        try:
            resolved = await _get_approved_provider(
                db,
                normalized_override["provider_config_id"],
                normalized_override.get("provider_model"),
                source="workspace_override",
                workspace_id=workspace_id,
            )
        except HTTPException:
            # Reads remain a truthful projection of the stored override. The
            # runtime resolver re-checks the reference and raises the stable
            # fail-closed error, allowing the task handler to persist a failed
            # prediction attempt rather than dying before snapshot creation.
            effective_provider = None
        else:
            effective["provider_config_id"] = str(resolved.id)
            effective["provider_model"] = resolved.model_name
            effective_provider = _safe_prediction_provider_metadata(resolved)
    elif normalized_override.get("provider_model"):
        resolved = await get_llm_config_for_scene(db, "oransim_prediction", "text_llm")
        if resolved is None:
            raise _provider_unavailable(None)
        resolved = ResolvedLLMConfig(
            id=resolved.id,
            label=resolved.label,
            provider=resolved.provider,
            api_key=resolved.api_key,
            base_url=resolved.base_url,
            model_name=normalized_override["provider_model"],
            is_active=resolved.is_active,
            is_approved=resolved.is_approved,
            source="workspace_override",
        )
        effective["provider_config_id"] = str(resolved.id)
        effective_provider = _safe_prediction_provider_metadata(resolved)
    return _prediction_response(
        effective,
        source="workspace_override",
        override=normalized_override,
        effective_provider=effective_provider,
    )


async def update_workspace_prediction_settings(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    updates: PredictionSettingsUpdate | dict,
) -> PredictionSettingsResponse:
    from app.models.system_setting import SystemSetting

    payload = _prediction_update_payload(updates)
    if "prediction_profile" in payload:
        payload["prediction_profile"] = validate_prediction_profile(payload["prediction_profile"])
    if "provider_config_id" in payload:
        provider = await _get_approved_provider(
            db,
            payload["provider_config_id"],
            payload.get("provider_model"),
            workspace_id=workspace_id,
        )
        payload["provider_config_id"] = str(provider.id)
        payload["provider_model"] = provider.model_name
    key = _prediction_workspace_key(workspace_id)
    row = await _read_system_setting(db, key)
    current = dict(row.value or {}) if row else {}
    current.update(payload)
    current = _normalize_prediction_override(current)
    if row is None:
        db.add(SystemSetting(key=key, value=current))
    else:
        row.value = current
    await db.flush()
    return await get_workspace_prediction_settings(db, workspace_id)


async def delete_workspace_prediction_settings(
    db: AsyncSession,
    workspace_id: uuid.UUID,
) -> PredictionSettingsResponse:
    row = await _read_system_setting(db, _prediction_workspace_key(workspace_id))
    if row is not None:
        await db.delete(row)
        await db.flush()
    return await get_prediction_defaults(db)


async def migrate_legacy_oransim_settings(db: AsyncSession) -> bool:
    """Copy legacy Oransim business values into v1 keys without deleting history."""

    from app.models.system_setting import SystemSetting

    if await _read_system_setting(db, PREDICTION_DEFAULTS_KEY) is not None:
        return False
    defaults, overrides = await _legacy_prediction_state(db)
    db.add(SystemSetting(key=PREDICTION_DEFAULTS_KEY, value=defaults))
    for workspace_id, values in overrides.items():
        db.add(SystemSetting(key=f"{PREDICTION_WORKSPACE_KEY_PREFIX}{workspace_id}", value=values))
    await db.flush()
    return True
