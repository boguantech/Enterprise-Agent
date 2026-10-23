from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import quote
import uuid

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.storage import LocalStorageAdapter
from app.api.deps import PaginationDep
from app.application.account_context_service import (
    ensure_asset_access,
    ensure_scope_access,
    get_request_user,
    require_account_workspace_id,
)
from app.application.asset_service import ASSET_UPLOAD_MAX_BYTES, AssetService
from app.config import settings
from app.application.task_service import enqueue_asset_parse
from app.database import get_db
from app.domain.enums import AssetType, ScopeType
from app.schemas.asset import (
    AssetCopyCreate,
    DamMediaReferenceCreate,
    AssetProcessingJobResponse,
    AssetResponse,
    AssetUpdate,
    AssetUploadMeta,
    DuplicateCheckResponse,
    TagAnalyticsResponse,
    TagAnalyticsItem,
)
from app.schemas.asset_slice import AssetSliceResponse
from app.schemas.common import PaginatedResponse
from app.schemas.dam_integration import DamListResponse, DamMediaProjection

router = APIRouter(prefix="/assets", tags=["assets"])
logger = logging.getLogger(__name__)


def get_storage() -> LocalStorageAdapter:
    return LocalStorageAdapter()


def _file_response_if_exists(path: str, *, media_type: str, filename: str | None = None) -> FileResponse:
    file_path = Path(path)
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not available")
    return FileResponse(str(file_path), media_type=media_type, filename=filename)


async def _proxy_dam_asset(
    *,
    svc: AssetService,
    asset,
    request: Request,
    db: AsyncSession,
    download: bool,
) -> Response:
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    access = await svc.get_dam_media_access(asset, local_user_id=user.id)
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
            async with client.stream("GET", access.url) as remote:
                if remote.status_code != 200:
                    raise HTTPException(status_code=502, detail="Source file could not be retrieved")
                content_length = remote.headers.get("Content-Length")
                if (
                    content_length is not None
                    and content_length.isdigit()
                    and int(content_length) > settings.DAM_PROXY_MAX_BYTES
                ):
                    raise HTTPException(status_code=413, detail="Source file exceeds the proxy size limit")
                body = bytearray()
                async for chunk in remote.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > settings.DAM_PROXY_MAX_BYTES:
                        raise HTTPException(status_code=413, detail="Source file exceeds the proxy size limit")
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise HTTPException(status_code=502, detail="Source file is temporarily unavailable") from exc
    headers = {"Cache-Control": "private, no-store"}
    if download:
        encoded_filename = quote(asset.file_name, safe="")
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_filename}"
    return Response(content=bytes(body), media_type=access.mime_type, headers=headers)


@router.post("/upload", response_model=AssetResponse, status_code=201)
async def upload_asset(
    request: Request,
    file: UploadFile = File(...),
    scope_type: ScopeType = Form(...),
    scope_id: uuid.UUID = Form(...),
    asset_type: AssetType = Form(...),
    language: str = Form("zh-CN"),
    db: AsyncSession = Depends(get_db),
    storage: LocalStorageAdapter = Depends(get_storage),
):
    await ensure_scope_access(db, request, scope_type=scope_type.value, scope_id=scope_id)
    content = await file.read(ASSET_UPLOAD_MAX_BYTES + 1)
    meta = AssetUploadMeta(
        scope_type=scope_type,
        scope_id=scope_id,
        asset_type=asset_type,
        language=language,
    )
    svc = AssetService(db, storage)
    asset = await svc.upload(content, file.filename or "unnamed", file.content_type, meta)

    # Commit NOW so the task worker (which opens its own session) can find the asset.
    await db.commit()
    await db.refresh(asset)

    await svc.create_processing_job(asset.id)
    await db.commit()
    await enqueue_asset_parse(db, asset.id)
    await db.commit()
    return svc.project_asset(asset)


@router.post("/copy", response_model=AssetResponse, status_code=201)
async def create_copy_asset(
    data: AssetCopyCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_scope_access(db, request, scope_type=data.scope_type.value, scope_id=data.scope_id)
    storage = get_storage()
    svc = AssetService(db, storage)
    asset = await svc.create_copy(data)
    await db.commit()
    await db.refresh(asset)
    return svc.project_asset(asset)


@router.post("/dam-references", response_model=AssetResponse, status_code=201)
async def reference_dam_media(
    data: DamMediaReferenceCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await require_account_workspace_id(db, request)
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    svc = AssetService(db, get_storage())
    asset = await svc.reference_dam_media(
        local_user_id=user.id,
        local_workspace_id=workspace_id,
        media_id=data.media_id,
    )
    if asset.parse_status == "pending":
        # Content tags DAM references with its own pipeline; a reference that
        # has not produced tags yet (fresh, or previously failed) is queued
        # here under the referencing actor's binding.
        await enqueue_asset_parse(db, asset.id, local_user_id=user.id)
    await db.commit()
    await db.refresh(asset)
    return svc.project_asset(asset)


@router.get("/dam-candidates", response_model=DamListResponse[DamMediaProjection])
async def list_dam_media_candidates(
    request: Request,
    q: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await require_account_workspace_id(db, request)
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    return await AssetService(db, get_storage()).list_dam_media(
        local_user_id=user.id,
        local_workspace_id=workspace_id,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get("/check-duplicate", response_model=DuplicateCheckResponse)
async def check_duplicate(
    request: Request,
    hash: str = Query(..., description="SHA-256 hex digest of the file"),
    scope_type: str | None = Query(None),
    scope_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    elif not scope_type and not scope_id:
        scope_type = "workspace"
        scope_id = await require_account_workspace_id(db, request)
    storage = get_storage()
    svc = AssetService(db, storage)
    asset = await svc.check_duplicate(hash, scope_type=scope_type, scope_id=scope_id)
    return DuplicateCheckResponse(
        exists=asset is not None,
        asset=svc.project_asset(asset) if asset is not None else None,
    )


@router.get("/search", response_model=PaginatedResponse[AssetResponse])
async def search_assets(
    request: Request,
    q: str | None = Query(None),
    asset_type: str | None = Query(None),
    tags: str | None = Query(None, description="Comma-separated tag list"),
    status: str | None = Query(None),
    scope_type: str | None = Query(None),
    scope_id: uuid.UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    elif not scope_type and not scope_id:
        scope_type = "workspace"
        scope_id = await require_account_workspace_id(db, request)
    storage = get_storage()
    svc = AssetService(db, storage)
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else None
    items, total = await svc.search(
        q=q,
        asset_type=asset_type,
        tags=tag_list,
        status=status,
        scope_type=scope_type,
        scope_id=scope_id,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=svc.project_assets(items),
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/highlights", response_model=PaginatedResponse[AssetSliceResponse])
async def get_highlights(
    request: Request,
    scope_type: str | None = Query(None),
    scope_id: uuid.UUID | None = Query(None),
    min_hook_score: float = Query(0.0, ge=0.0, le=1.0),
    min_proof_score: float = Query(0.0, ge=0.0, le=1.0),
    min_reuse_score: float = Query(0.0, ge=0.0, le=1.0),
    slice_type: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    elif not scope_type and not scope_id:
        scope_type = "workspace"
        scope_id = await require_account_workspace_id(db, request)
    storage = get_storage()
    svc = AssetService(db, storage)
    items, total = await svc.get_highlights(
        scope_type=scope_type,
        scope_id=scope_id,
        min_hook_score=min_hook_score,
        min_proof_score=min_proof_score,
        min_reuse_score=min_reuse_score,
        slice_type=slice_type,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/tag-analytics", response_model=TagAnalyticsResponse)
async def get_tag_analytics(
    request: Request,
    scope_type: str | None = Query(None),
    scope_id: uuid.UUID | None = Query(None),
    asset_type: str | None = Query(None),
    category: str | None = Query(None, description="Filter by tag category (e.g. subject, usage, selling_point)"),
    db: AsyncSession = Depends(get_db),
):
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    elif not scope_type and not scope_id:
        scope_type = "workspace"
        scope_id = await require_account_workspace_id(db, request)
    storage = get_storage()
    svc = AssetService(db, storage)
    rows = await svc.get_tag_analytics(
        scope_type=scope_type,
        scope_id=scope_id,
        asset_type=asset_type,
        category=category,
    )
    return TagAnalyticsResponse(items=[TagAnalyticsItem(**r) for r in rows])


@router.get("", response_model=PaginatedResponse[AssetResponse])
async def list_assets(
    pagination: PaginationDep,
    request: Request,
    scope_type: str | None = Query(None),
    scope_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    elif not scope_type and not scope_id:
        scope_type = "workspace"
        scope_id = await require_account_workspace_id(db, request)
    storage = get_storage()
    svc = AssetService(db, storage)
    items, total = await svc.list(scope_type=scope_type, scope_id=scope_id, **pagination)
    return PaginatedResponse(items=svc.project_assets(items), total=total, **pagination)


@router.get("/{asset_id}/thumbnail")
async def get_thumbnail(
    asset_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Serve the asset's stored thumbnail (preview_uri).

    For images uploaded BEFORE thumbnail generation was added, the
    field is null — fall back to the original file so old grids
    don't render broken images. The frontend always points at
    /thumbnail for image cards regardless of asset age; the
    fallback keeps that uniform until a back-fill job populates
    preview_uri for legacy assets.
    """
    logger.info(
        "asset thumbnail request asset_id=%s user_id=%r cookies=%s",
        asset_id,
        getattr(request.state, "user_id", None),
        sorted(request.cookies.keys()),
    )
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    asset = await svc.get(asset_id)
    if asset.source_domain == "dam":
        if asset.asset_type != "image":
            raise HTTPException(status_code=404, detail="Thumbnail not available")
        return await _proxy_dam_asset(
            svc=svc,
            asset=asset,
            request=request,
            db=db,
            download=False,
        )
    if asset.preview_uri:
        path = storage.get_absolute_path(asset.preview_uri)
        if Path(path).is_file():
            return _file_response_if_exists(path, media_type="image/jpeg")
    # Backfill fallback: image originals are visually equivalent to
    # their thumbnail (just bigger). Videos without preview_uri have
    # no still frame to serve, so 404 is correct there.
    if asset.asset_type == "image" and asset.storage_uri:
        path = storage.get_absolute_path(asset.storage_uri)
        return _file_response_if_exists(path, media_type=asset.mime_type or "image/jpeg")
    raise HTTPException(status_code=404, detail="Thumbnail not available")


@router.get("/{asset_id}/file")
async def get_file(
    asset_id: uuid.UUID,
    request: Request,
    download: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    logger.info(
        "asset file request asset_id=%s download=%s user_id=%r cookies=%s",
        asset_id,
        download,
        getattr(request.state, "user_id", None),
        sorted(request.cookies.keys()),
    )
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    asset = await svc.get(asset_id)
    if asset.source_domain == "dam":
        return await _proxy_dam_asset(
            svc=svc,
            asset=asset,
            request=request,
            db=db,
            download=download,
        )
    # Text assets are persisted in ``content_text`` and intentionally have no
    # storage object.  Serving the same field from the file endpoint keeps the
    # generic "查看" action usable for callers that do not special-case copy
    # assets (older clients did this).
    if asset.asset_type == "copy":
        if not asset.content_text:
            raise HTTPException(status_code=404, detail="File not available")
        headers = {"Cache-Control": "private, no-store"}
        if download:
            encoded_filename = quote(asset.file_name or "copy.txt", safe="")
            headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_filename}"
        return PlainTextResponse(
            content=asset.content_text,
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )
    if not asset.storage_uri:
        raise HTTPException(status_code=404, detail="File not available")
    path = storage.get_absolute_path(asset.storage_uri)
    if download:
        return _file_response_if_exists(
            path,
            media_type=asset.mime_type or "application/octet-stream",
            filename=asset.file_name,
        )
    return _file_response_if_exists(path, media_type=asset.mime_type or "application/octet-stream")


@router.patch("/{asset_id}", response_model=AssetResponse)
async def update_asset(
    asset_id: uuid.UUID,
    data: AssetUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    asset = await svc.update_asset(asset_id, title=data.title, tags_json=data.tags_json)
    return svc.project_asset(asset)


@router.delete("/{asset_id}", status_code=204)
async def delete_asset(
    asset_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    await svc.delete_asset(asset_id)


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    return svc.project_asset(await svc.get(asset_id))


@router.get("/{asset_id}/processing-jobs", response_model=list[AssetProcessingJobResponse])
async def list_processing_jobs(
    asset_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    return await svc.get_processing_jobs(asset_id)


@router.post("/{asset_id}/parse", response_model=AssetResponse)
async def trigger_parse(
    asset_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    actor = await get_request_user(db, request)
    asset = await svc.prepare_parse(asset_id)

    await svc.create_processing_job(asset_id)
    await enqueue_asset_parse(db, asset_id, local_user_id=actor.id if actor else None)
    await db.commit()
    await db.refresh(asset)
    return svc.project_asset(asset)


@router.get("/{asset_id}/slices", response_model=list[AssetSliceResponse])
async def list_slices(
    asset_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    storage = get_storage()
    svc = AssetService(db, storage)
    await ensure_asset_access(db, request, asset_id)
    return await svc.get_slices(asset_id)
