"""Workspace-scoped tag dimension and option CRUD."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from dependencies.service_auth import require_content_hmac_actor, store_safe_response
from models.media_file import TagDimension, TagOption
from integrations.contract import contract_ok, contract_page
from schemas.media import (
    TagDimensionCreateRequest,
    TagDimensionPatchRequest,
    TagOptionCreateRequest,
    TagOptionPatchRequest,
)

router = APIRouter(prefix="/tag-dimensions", tags=["tag-dimensions"])


def _serialize(dimension: TagDimension) -> dict:
    return {
        "id": dimension.id,
        "workspace_id": dimension.workspace_id,
        "name": dimension.name,
        "is_system": dimension.is_system,
        "ai_prompt": dimension.ai_prompt,
        "order": dimension.order,
        "options": [
            {"id": option.id, "dimension_id": option.dimension_id, "value": option.value,
             "ai_style_prompt": option.ai_style_prompt, "order": option.order}
            for option in sorted(dimension.options or [], key=lambda item: (item.order, str(item.id)))
        ],
    }


def _workspace_dimension_query(workspace_id: uuid.UUID):
    return or_(TagDimension.workspace_id == workspace_id, TagDimension.is_system.is_(True))


@router.get("", response_model=dict, dependencies=[Depends(require_content_hmac_actor("dam_downloader"))])
async def list_tag_dimensions(
    workspace_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    count_result = await db.execute(select(TagDimension.id).where(_workspace_dimension_query(workspace_id)))
    total = len(count_result.all())
    result = await db.execute(
        select(TagDimension)
        .options(selectinload(TagDimension.options))
        .where(_workspace_dimension_query(workspace_id))
        .order_by(TagDimension.order, TagDimension.name, TagDimension.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return contract_page([_serialize(item) for item in result.scalars().all()], total, page, page_size)


@router.post("", response_model=dict, status_code=201, dependencies=[Depends(require_content_hmac_actor("dam_editor"))])
async def create_tag_dimension(
    workspace_id: uuid.UUID,
    body: TagDimensionCreateRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=getattr(request.state, "replay_status", 200), content=request.state.replay_response)
    dimension = TagDimension(workspace_id=workspace_id, name=body.name, ai_prompt=body.ai_prompt, order=body.order, is_system=False)
    db.add(dimension)
    await db.flush()
    for item in body.options:
        db.add(TagOption(dimension_id=dimension.id, value=item.value, ai_style_prompt=item.ai_style_prompt, order=item.order))
    await db.commit()
    result = await db.execute(select(TagDimension).options(selectinload(TagDimension.options)).where(TagDimension.id == dimension.id))
    response = contract_ok(_serialize(result.scalar_one()))
    store_safe_response(request, status_code=201, response=response)
    return response


@router.get("/{dimension_id}", response_model=dict, dependencies=[Depends(require_content_hmac_actor("dam_downloader"))])
async def get_tag_dimension(workspace_id: uuid.UUID, dimension_id: uuid.UUID, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(TagDimension).options(selectinload(TagDimension.options)).where(TagDimension.id == dimension_id, _workspace_dimension_query(workspace_id)))
    dimension = result.scalar_one_or_none()
    if dimension is None:
        raise HTTPException(404, "Tag dimension not found")
    return contract_ok(_serialize(dimension))


@router.patch("/{dimension_id}", response_model=dict, dependencies=[Depends(require_content_hmac_actor("dam_admin"))])
async def patch_tag_dimension(workspace_id: uuid.UUID, dimension_id: uuid.UUID, body: TagDimensionPatchRequest, request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=getattr(request.state, "replay_status", 200), content=request.state.replay_response)
    dimension = (await db.execute(select(TagDimension).where(TagDimension.id == dimension_id, TagDimension.workspace_id == workspace_id))).scalar_one_or_none()
    if dimension is None:
        raise HTTPException(404, "Tag dimension not found")
    for field in ("name", "ai_prompt", "order"):
        value = getattr(body, field)
        if value is not None:
            setattr(dimension, field, value)
    await db.commit()
    result = await db.execute(select(TagDimension).options(selectinload(TagDimension.options)).where(TagDimension.id == dimension_id))
    response = contract_ok(_serialize(result.scalar_one()))
    store_safe_response(request, status_code=200, response=response)
    return response


@router.delete("/{dimension_id}", status_code=204, dependencies=[Depends(require_content_hmac_actor("dam_admin"))])
async def delete_tag_dimension(workspace_id: uuid.UUID, dimension_id: uuid.UUID, request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi import Response
        return Response(status_code=204)
    dimension = (await db.execute(select(TagDimension).where(TagDimension.id == dimension_id, TagDimension.workspace_id == workspace_id))).scalar_one_or_none()
    if dimension is None:
        raise HTTPException(404, "Tag dimension not found")
    await db.delete(dimension)
    try:
        await db.commit()
    except IntegrityError as exc:
        # Deleting the dimension cascades to its options, and an option that is
        # still attached to a media file (`dam.media_tags`) blocks the cascade.
        # Reported as 409 rather than the 500 the raw violation produced: the
        # caller can resolve it by detaching the tag first.
        await db.rollback()
        raise HTTPException(409, "TAG_DIMENSION_IN_USE") from exc
    store_safe_response(request, status_code=204, response={})


@router.post("/{dimension_id}/options", response_model=dict, status_code=201, dependencies=[Depends(require_content_hmac_actor("dam_editor"))])
async def create_tag_option(workspace_id: uuid.UUID, dimension_id: uuid.UUID, body: TagOptionCreateRequest, request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=getattr(request.state, "replay_status", 200), content=request.state.replay_response)
    dimension = (await db.execute(select(TagDimension).where(TagDimension.id == dimension_id, TagDimension.workspace_id == workspace_id))).scalar_one_or_none()
    if dimension is None:
        raise HTTPException(404, "Tag dimension not found")
    option = TagOption(dimension_id=dimension_id, value=body.value, ai_style_prompt=body.ai_style_prompt, order=body.order)
    db.add(option)
    await db.commit()
    await db.refresh(option)
    response = contract_ok({"id": option.id, "dimension_id": option.dimension_id, "value": option.value, "ai_style_prompt": option.ai_style_prompt, "order": option.order})
    store_safe_response(request, status_code=201, response=response)
    return response


@router.patch("/{dimension_id}/options/{option_id}", response_model=dict, dependencies=[Depends(require_content_hmac_actor("dam_editor"))])
async def patch_tag_option(workspace_id: uuid.UUID, dimension_id: uuid.UUID, option_id: uuid.UUID, body: TagOptionPatchRequest, request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=getattr(request.state, "replay_status", 200), content=request.state.replay_response)
    option = (await db.execute(select(TagOption).join(TagDimension).where(TagOption.id == option_id, TagOption.dimension_id == dimension_id, TagDimension.workspace_id == workspace_id))).scalar_one_or_none()
    if option is None:
        raise HTTPException(404, "Tag option not found")
    for field in ("value", "ai_style_prompt", "order"):
        value = getattr(body, field)
        if value is not None:
            setattr(option, field, value)
    await db.commit()
    response = contract_ok({"id": option.id, "dimension_id": option.dimension_id, "value": option.value, "ai_style_prompt": option.ai_style_prompt, "order": option.order})
    store_safe_response(request, status_code=200, response=response)
    return response


@router.delete("/{dimension_id}/options/{option_id}", status_code=204, dependencies=[Depends(require_content_hmac_actor("dam_editor"))])
async def delete_tag_option(workspace_id: uuid.UUID, dimension_id: uuid.UUID, option_id: uuid.UUID, request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi import Response
        return Response(status_code=204)
    option = (await db.execute(select(TagOption).join(TagDimension).where(TagOption.id == option_id, TagOption.dimension_id == dimension_id, TagDimension.workspace_id == workspace_id))).scalar_one_or_none()
    if option is None:
        raise HTTPException(404, "Tag option not found")
    await db.delete(option)
    try:
        await db.commit()
    except IntegrityError as exc:
        # The option is still attached to at least one media file
        # (`dam.media_tags.tag_option_id`). Without this the foreign-key
        # violation reached the client as a 500, which reads as a server fault
        # when it is in fact a conflict the caller can act on: detach the tag
        # first. `dam.media_tags` has no ON DELETE behaviour, so this is the
        # intended constraint, not a bug in the schema.
        await db.rollback()
        raise HTTPException(409, "TAG_OPTION_IN_USE") from exc
    store_safe_response(request, status_code=204, response={})
