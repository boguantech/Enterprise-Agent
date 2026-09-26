from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_admin_user, require_global_admin_user
from app.application.setting_service import (
    activate_llm_config,
    create_llm_config,
    delete_llm_config,
    fetch_llm_models,
    get_endpoint_models,
    get_media_capability_configs,
    get_scene_configs,
    list_llm_configs,
    load_llm_model_catalog_policy,
    update_llm_config,
    update_media_capability_configs,
    update_scene_configs,
    validate_llm_connection,
    delete_workspace_prediction_settings,
    get_prediction_defaults,
    get_workspace_prediction_settings,
    update_prediction_defaults,
    update_workspace_prediction_settings,
)
from app.schemas.setting import (
    EndpointModelsResponse,
    LLMConfigCreate,
    LLMConfigResponse,
    LLMConfigUpdate,
    LLMFetchModelsRequest,
    LLMFetchModelsResponse,
    LLMSceneConfigsResponse,
    LLMSceneConfigsUpdate,
    LLMValidateRequest,
    McpTokenCreate,
    McpTokenCreatedResponse,
    McpTokenResponse,
    MediaCapabilitiesResponse,
    MediaCapabilitiesUpdateRequest,
    PredictionBusinessSettingsResponse,
    PredictionBusinessSettingsUpdate,
    PredictionBusinessSettingsValues,
    PredictionSettingsResponse,
    PredictionSettingsUpdate,
)

router = APIRouter(prefix="/settings", tags=["settings"])
workspace_prediction_router = APIRouter(prefix="/workspaces", tags=["settings"])


def _require_workspace_switch(
    selected_workspace_id: object, workspace_id: uuid.UUID
) -> None:
    """Global admins must explicitly select the Workspace they are editing."""
    headers = getattr(selected_workspace_id, "headers", None)
    raw = (
        headers.get("x-workspace-id") if headers is not None else selected_workspace_id
    )
    raw = str(raw or "").strip()
    if not raw or raw.lower() != str(workspace_id).lower():
        raise HTTPException(
            status_code=403,
            detail={
                "code": "CONTENT_WORKSPACE_SCOPE_REQUIRED",
                "message": "Select the target Workspace before editing prediction settings",
            },
        )


def _business_prediction_response(
    result: PredictionSettingsResponse,
) -> PredictionBusinessSettingsResponse:
    override = None
    if result.override is not None:
        override = PredictionBusinessSettingsUpdate(
            persona_ai_enabled=result.override.persona_ai_enabled,
            prediction_profile=result.override.prediction_profile,
        )
    return PredictionBusinessSettingsResponse(
        persona_ai_enabled=result.persona_ai_enabled,
        prediction_profile=result.prediction_profile,
        effective=PredictionBusinessSettingsValues(
            persona_ai_enabled=result.effective.persona_ai_enabled,
            prediction_profile=result.effective.prediction_profile,
        ),
        source=result.source,
        override=override,
    )


@router.get("/prediction-defaults", response_model=PredictionBusinessSettingsResponse)
async def get_prediction_defaults_endpoint(
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return _business_prediction_response(await get_prediction_defaults(db))


@router.patch("/prediction-defaults", response_model=PredictionBusinessSettingsResponse)
async def update_prediction_defaults_endpoint(
    data: PredictionBusinessSettingsUpdate,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    internal = PredictionSettingsUpdate(**data.model_dump(exclude_unset=True))
    return _business_prediction_response(await update_prediction_defaults(db, internal))


@workspace_prediction_router.get(
    "/{workspace_id}/settings/prediction",
    response_model=PredictionBusinessSettingsResponse,
)
async def get_workspace_prediction_endpoint(
    workspace_id: uuid.UUID,
    x_workspace_id: Annotated[
        str | None,
        Header(
            alias="X-Workspace-ID", description="Explicitly selected Workspace scope"
        ),
    ] = None,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    _require_workspace_switch(x_workspace_id, workspace_id)
    return _business_prediction_response(
        await get_workspace_prediction_settings(db, workspace_id)
    )


@workspace_prediction_router.patch(
    "/{workspace_id}/settings/prediction",
    response_model=PredictionBusinessSettingsResponse,
)
async def update_workspace_prediction_endpoint(
    workspace_id: uuid.UUID,
    data: PredictionBusinessSettingsUpdate,
    x_workspace_id: Annotated[
        str | None,
        Header(
            alias="X-Workspace-ID", description="Explicitly selected Workspace scope"
        ),
    ] = None,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    _require_workspace_switch(x_workspace_id, workspace_id)
    internal = PredictionSettingsUpdate(**data.model_dump(exclude_unset=True))
    return _business_prediction_response(
        await update_workspace_prediction_settings(db, workspace_id, internal)
    )


@workspace_prediction_router.delete(
    "/{workspace_id}/settings/prediction",
    response_model=PredictionBusinessSettingsResponse,
)
async def delete_workspace_prediction_endpoint(
    workspace_id: uuid.UUID,
    x_workspace_id: Annotated[
        str | None,
        Header(
            alias="X-Workspace-ID", description="Explicitly selected Workspace scope"
        ),
    ] = None,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    _require_workspace_switch(x_workspace_id, workspace_id)
    return _business_prediction_response(
        await delete_workspace_prediction_settings(db, workspace_id)
    )


@router.get("/llm", response_model=list[LLMConfigResponse])
async def list_llm(
    _admin=Depends(require_global_admin_user), db: AsyncSession = Depends(get_db)
):
    return await list_llm_configs(db)


@router.post("/llm", response_model=LLMConfigResponse, status_code=201)
async def create_llm(
    data: LLMConfigCreate,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await create_llm_config(db, data)


@router.post("/llm/fetch-models", response_model=LLMFetchModelsResponse)
async def fetch_llm_models_endpoint(
    data: LLMFetchModelsRequest,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    models, recommended = await fetch_llm_models(
        data.api_key,
        data.base_url,
        data.provider,
        policy=await load_llm_model_catalog_policy(db),
    )
    return LLMFetchModelsResponse(models=models, recommended=recommended)


@router.post("/llm/validate")
async def validate_llm(
    data: LLMValidateRequest,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    await validate_llm_connection(
        data.api_key,
        data.base_url,
        data.model_name,
        data.provider,
        policy=await load_llm_model_catalog_policy(db),
    )
    return {"ok": True}


@router.get("/llm/{config_id}/models", response_model=EndpointModelsResponse)
async def get_llm_endpoint_models(
    config_id: str,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the chat-capable models served by this endpoint (5-min cache)."""
    return EndpointModelsResponse(models=await get_endpoint_models(db, config_id))


@router.get("/llm/scenes", response_model=LLMSceneConfigsResponse)
async def get_llm_scenes(
    lang: str = "zh-CN",
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_scene_configs(db, language=lang)


@router.put("/llm/scenes", response_model=LLMSceneConfigsResponse)
async def update_llm_scenes(
    data: LLMSceneConfigsUpdate,
    lang: str = "zh-CN",
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_scene_configs(db, data, language=lang)


@router.get("/media-capabilities", response_model=MediaCapabilitiesResponse)
async def get_media_capabilities(
    lang: str = "zh-CN",
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_media_capability_configs(db, language=lang)


@router.put("/media-capabilities", response_model=MediaCapabilitiesResponse)
async def update_media_capabilities(
    data: MediaCapabilitiesUpdateRequest,
    lang: str = "zh-CN",
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_media_capability_configs(db, data, language=lang)


@router.put("/llm/{config_id}", response_model=LLMConfigResponse)
async def update_llm(
    config_id: uuid.UUID,
    data: LLMConfigUpdate,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_llm_config(db, config_id, data)


@router.delete("/llm/{config_id}", status_code=204)
async def delete_llm(
    config_id: uuid.UUID,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    await delete_llm_config(db, config_id)


@router.post("/llm/{config_id}/activate", response_model=LLMConfigResponse)
async def activate_llm(
    config_id: uuid.UUID,
    _admin=Depends(require_global_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await activate_llm_config(db, config_id)


# ── MCP Tokens ──────────────────────────────────────────────────


@router.get("/mcp-tokens", response_model=list[McpTokenResponse])
async def list_mcp_tokens(
    _admin=Depends(require_admin_user), db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    from app.models.mcp_token import McpToken

    result = await db.execute(select(McpToken).order_by(McpToken.created_at.desc()))
    tokens = result.scalars().all()
    return [
        McpTokenResponse(
            id=str(t.id),
            label=t.label,
            token_preview=f"••••{t.token_hash[:8]}",
            created_at=t.created_at.isoformat() if t.created_at else "",
            last_used_at=t.last_used_at.isoformat() if t.last_used_at else None,
            workspace_id=t.workspace_id,
            tool_profiles=list(t.tool_profiles_json or []),
            is_active=t.is_active,
            expires_at=t.expires_at,
        )
        for t in tokens
    ]


@router.post("/mcp-tokens", response_model=McpTokenCreatedResponse, status_code=201)
async def create_mcp_token(
    data: McpTokenCreate,
    _admin=Depends(require_admin_user),
    db: AsyncSession = Depends(get_db),
):
    import hashlib
    import secrets
    from app.models.mcp_token import McpToken
    from app.models.workspace import Workspace
    from app.mcp_security import TOOL_GROUPS

    if not data.tool_profiles or any(profile not in TOOL_GROUPS or profile == "assistant-v1" for profile in data.tool_profiles):
        raise HTTPException(status_code=422, detail="Invalid MCP tool profile")
    if await db.get(Workspace, data.workspace_id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if getattr(_admin, "content_role", None) == "workspace_admin" and data.workspace_id != _admin.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace scope is not authorized for this account")

    raw_token = secrets.token_hex(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    token = McpToken(
        label=data.label,
        token_hash=token_hash,
        workspace_id=data.workspace_id,
        tool_profiles_json=sorted(set(data.tool_profiles)),
        is_active=True,
        expires_at=data.expires_at,
        created_by_user_id=_admin.id,
    )
    db.add(token)
    await db.commit()
    await db.refresh(token)

    return McpTokenCreatedResponse(
        id=str(token.id),
        label=token.label,
        token_preview=f"••••{token_hash[:8]}",
        created_at=token.created_at.isoformat() if token.created_at else "",
        raw_token=raw_token,
        workspace_id=token.workspace_id,
        tool_profiles=list(token.tool_profiles_json or []),
        is_active=token.is_active,
        expires_at=token.expires_at,
    )


@router.delete("/mcp-tokens/{token_id}", status_code=204)
async def delete_mcp_token(
    token_id: uuid.UUID,
    _admin=Depends(require_admin_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models.mcp_token import McpToken

    token = await db.get(McpToken, token_id)
    if not token:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Token not found")
    if getattr(_admin, "content_role", None) == "workspace_admin" and token.workspace_id != _admin.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace scope is not authorized for this account")
    await db.delete(token)
    await db.commit()
