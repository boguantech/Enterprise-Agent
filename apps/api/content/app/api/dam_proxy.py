"""Content-owned proxy for browser access to DAM resources."""
from __future__ import annotations

import uuid
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.dam_contract import DamContractError, get_dam_contract_client
from app.api.deps import get_db
from app.application.account_context_service import enforce_request_workspace_id, require_request_user
from app.application.dam_identity_service import DamBindingError, dam_binding_resolver

router = APIRouter(prefix="/dam-proxy", tags=["dam-proxy"])


async def _binding(db: AsyncSession, request: Request):
    user = await require_request_user(db, request)
    workspace_id = await enforce_request_workspace_id(db, request, None)
    if workspace_id is None:
        raise HTTPException(400, "X-Workspace-Id is required for DAM access")
    try:
        return await dam_binding_resolver.resolve(
            db, local_user_id=user.id, local_workspace_id=workspace_id
        )
    except DamBindingError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


def _contract_http_error(exc: DamContractError) -> HTTPException:
    return HTTPException(exc.status_code, exc.message)


@router.get("/media")
async def list_media(
    request: Request,
    db: AsyncSession = Depends(get_db),
    type: str | None = Query(None),
    script_id: uuid.UUID | None = Query(None),
    uploader_id: uuid.UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    q: str | None = Query(None),
    folder_name: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    binding = await _binding(db, request)
    query: dict[str, Any] = {"page": page, "page_size": page_size}
    for key, value in {"type": type, "script_id": script_id, "uploader_id": uploader_id,
                       "date_from": date_from, "date_to": date_to, "q": q,
                       "folder_name": folder_name}.items():
        if value is not None:
            query[key] = str(value)
    try:
        return (await get_dam_contract_client().list_media(binding=binding, query=query)).model_dump(mode="json")
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/{media_id}")
async def get_media(media_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_media(binding=binding, media_id=media_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/{media_id}/download")
async def download_media(media_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_media_download(binding=binding, media_id=media_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/videos")
async def list_videos(
    request: Request,
    db: AsyncSession = Depends(get_db),
    review_status: str | None = Query(None),
    uploader_id: uuid.UUID | None = Query(None),
    script_id: uuid.UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    binding = await _binding(db, request)
    query: dict[str, Any] = {"page": page, "page_size": page_size}
    for key, value in {"review_status": review_status, "uploader_id": uploader_id, "script_id": script_id}.items():
        if value is not None:
            query[key] = str(value)
    try:
        return (await get_dam_contract_client().list_videos(binding=binding, query=query)).model_dump(mode="json")
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/videos/{video_id}")
async def get_video(video_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_video(binding=binding, video_id=video_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/videos/{video_id}/download")
async def download_video(video_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_video_download(binding=binding, video_id=video_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc
