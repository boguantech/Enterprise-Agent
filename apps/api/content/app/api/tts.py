from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.application.provider_access_service import assert_provider_authorized
from app.application.quota_service import (
    create_content_audit_record,
    create_usage_event,
    enforce_quota,
    finalize_usage_event,
    summarize_text_payload,
)
from app.adapters.tts.factory import get_tts_provider
from app.exceptions import AppError
from app.schemas.tts import TTSSynthesizeRequest, TTSSynthesizeResponse


# ``POST /api/v1/tts/synthesize``'s HTTP registration was withdrawn by
# ``close-content-unwired-surface-gaps`` (acceptance ``ORPHAN-03``): the route
# had zero callers in any surface, while the sibling voice-suggestion capability
# (``/brandkits/{kit_id}/voice-suggestion-jobs``) is the one really wired into
# the product UI (``frontend/src/lib/api/brands.ts``). One implementation only.
#
# The application-layer implementation below STAYS, mirroring the
# ``content-forms`` / ``campaign-types`` precedent: the capability is retained
# in-process (importable, testable, callable by a future server-side surface)
# even though no HTTP route exposes it. Re-exposing it is a one-line change.
async def synthesize_tts(
    data: TTSSynthesizeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await get_request_user(db, request)
    request_units = len(data.text)
    await enforce_quota(db, user=user, capability="tts", request_units=request_units)
    preset, provider_config = await resolve_capability_provider(db, "tts")
    if not provider_config:
        raise AppError("TTS_NOT_CONFIGURED", "No TTS capability preset is configured", 400)
    await assert_provider_authorized(
        db,
        provider_kind="media",
        provider_config_id=provider_config.id,
        workspace_id=user.workspace_id if user else None,
        capability="tts",
    )
    usage_event = await create_usage_event(
        db,
        user=user,
        workspace_id=user.workspace_id if user else None,
        capability="tts",
        preset_id=preset.id if preset else None,
        provider_code=provider_config.provider_code or provider_config.provider,
        model_code=preset.model_code if preset else None,
        request_units=request_units,
        object_type="tts_request",
        detail_json={"text_length": len(data.text)},
    )
    try:
        provider = get_tts_provider(
            provider_config.provider_code or provider_config.provider,
            decrypt_secret_map(provider_config.credentials or {}),
            defaults={
                "model": preset.model_code if preset else None,
                "voice_id": data.voice_id or (preset.voice_id if preset else None),
            },
        )
        audio_url = await provider.synthesize_speech(
            data.text,
            voice_id=data.voice_id or (preset.voice_id if preset else None),
        )
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="tts",
            object_type="tts_request",
            status="completed",
            request_summary=summarize_text_payload(data.text),
            output_summary="Audio generated",
        )
        await finalize_usage_event(db, usage_event, status="completed", output_units=request_units)
        await db.commit()
        return TTSSynthesizeResponse(audio_url=audio_url)
    except Exception as exc:
        code = exc.code if isinstance(exc, AppError) else "TTS_FAILED"
        await finalize_usage_event(db, usage_event, status="failed", error_code=code, error_message=str(exc))
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="tts",
            object_type="tts_request",
            status="failed",
            request_summary=summarize_text_payload(data.text),
            output_summary=str(exc),
        )
        await db.commit()
        raise
