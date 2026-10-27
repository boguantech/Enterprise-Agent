"""Content-owned proxy for browser access to DAM resources."""
from __future__ import annotations

import uuid
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.dam_contract import DamContractError, get_dam_contract_client
from app.schemas.dam_integration import DamUploadTaskCreate, DamReviewCommand
from app.api.deps import get_db
from app.application.account_context_service import enforce_request_workspace_id, require_request_user
from app.application.dam_identity_service import DamBindingError, dam_binding_resolver

router = APIRouter(prefix="/dam-proxy", tags=["dam-proxy"])


async def _binding(db: AsyncSession, request: Request):
    # DAM domain surface: gate on DAM access, never on Content access. A DAM-only
    # identity (``content_role='none'``) has no Content role but is a first-class
    # DAM user, so reusing the Content gate here would lock it out of its own domain.
    user = await require_request_user(db, request, domain="dam")
    workspace_id = await enforce_request_workspace_id(db, request, None, domain="dam")
    if workspace_id is None:
        raise HTTPException(400, "X-Workspace-Id is required for DAM access")
    try:
        binding = await dam_binding_resolver.resolve(
            db, local_user_id=user.id, local_workspace_id=workspace_id
        )
        request.state.local_user_id = user.id
        return binding
    except DamBindingError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


def _contract_http_error(exc: DamContractError) -> HTTPException:
    return HTTPException(exc.status_code, exc.message)


@router.post("/upload-tasks")
async def create_upload_task(
    body: DamUploadTaskCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().create_upload_task(
            binding=binding,
            request=body,
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.post("/upload-tasks/{task_id}/policy")
async def renew_upload_policy(task_id: uuid.UUID, request: Request,
    db: AsyncSession = Depends(get_db), idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().renew_upload_policy(
            binding=binding, task_id=task_id, idempotency_key=idempotency_key)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.post("/upload-tasks/{task_id}/confirm")
async def confirm_upload_task(
    task_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().confirm_upload_task(
            binding=binding,
            task_id=task_id,
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/upload-tasks/{task_id}")
async def get_upload_task(
    task_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_upload_task(binding=binding, task_id=task_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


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
    query: dict[str, Any] = {"page": page, "page_size": page_size, "actor_id": str(binding.dam_actor_id)}
    for key, value in {"type": type, "script_id": script_id, "uploader_id": uploader_id,
                       "date_from": date_from, "date_to": date_to, "q": q,
                       "folder_name": folder_name}.items():
        if value is not None:
            query[key] = str(value)
    try:
        return (await get_dam_contract_client().list_media(binding=binding, query=query)).model_dump(mode="json")
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/folders")
async def list_folders(
    request: Request,
    db: AsyncSession = Depends(get_db),
    prefix: str | None = Query(None, max_length=255),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    binding = await _binding(db, request)
    query: dict[str, Any] = {"page": page, "page_size": page_size}
    if prefix is not None:
        query["prefix"] = prefix
    try:
        return (await get_dam_contract_client().list_folders(binding=binding, query=query)).model_dump(mode="json")
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/folders/download-link")
async def create_folder_download(
    request: Request,
    db: AsyncSession = Depends(get_db),
    folder_name: str = Query(..., min_length=1, max_length=255),
):
    """Enqueue a folder archive task on DAM; any folder size takes this path."""
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().create_folder_download(
            binding=binding, folder_name=folder_name
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/folders/download-tasks/{task_id}")
async def get_folder_download_task(
    task_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Poll the archive task until DAM reports a terminal state."""
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_folder_download(
            binding=binding, task_id=task_id
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/tag-dimensions")
async def list_tag_dimensions(
    request: Request,
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    binding = await _binding(db, request)
    try:
        return (await get_dam_contract_client().list_tag_dimensions(
            binding=binding, query={"page": page, "page_size": page_size}
        )).model_dump(mode="json")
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


@router.patch("/media/{media_id}/tags")
async def patch_media_tags(
    media_id: uuid.UUID,
    body: dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    """浏览器改标签；写入结果以 DAM 回读的真实投影返回，不做伪确认。"""
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    raw_ids = body.get("tag_option_ids")
    if raw_ids is None:
        raw_ids = []
    if not isinstance(raw_ids, list):
        raise HTTPException(422, "REQUEST_INVALID")
    try:
        option_ids = [uuid.UUID(str(value)) for value in raw_ids]
    except ValueError as exc:
        raise HTTPException(422, "REQUEST_INVALID") from exc
    try:
        data = await get_dam_contract_client().patch_media_tags(
            binding=binding,
            media_id=media_id,
            tag_option_ids=option_ids,
            city=str(body.get("city") or ""),
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/{media_id}/ai-tags")
async def get_media_ai_tags(media_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_media_ai_tags(binding=binding, media_id=media_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.post("/media/{media_id}/ai-tags/retry")
async def retry_media_ai_tags(
    media_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().retry_media_ai_tags(
            binding=binding,
            media_id=media_id,
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.post("/tag-dimensions", status_code=status.HTTP_201_CREATED)
async def create_tag_dimension(
    body: dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().create_tag_dimension(
            binding=binding, body=body, idempotency_key=idempotency_key
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.patch("/tag-dimensions/{dimension_id}")
async def patch_tag_dimension(
    dimension_id: uuid.UUID,
    body: dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().patch_tag_dimension(
            binding=binding,
            dimension_id=dimension_id,
            body=body,
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.delete("/tag-dimensions/{dimension_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tag_dimension(
    dimension_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        await get_dam_contract_client().delete_tag_dimension(
            binding=binding, dimension_id=dimension_id, idempotency_key=idempotency_key
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.post("/tag-dimensions/{dimension_id}/options", status_code=status.HTTP_201_CREATED)
async def create_tag_option(
    dimension_id: uuid.UUID,
    body: dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().create_tag_option(
            binding=binding,
            dimension_id=dimension_id,
            body=body,
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.patch("/tag-dimensions/{dimension_id}/options/{option_id}")
async def patch_tag_option(
    dimension_id: uuid.UUID,
    option_id: uuid.UUID,
    body: dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        data = await get_dam_contract_client().patch_tag_option(
            binding=binding,
            dimension_id=dimension_id,
            option_id=option_id,
            body=body,
            idempotency_key=idempotency_key,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.delete(
    "/tag-dimensions/{dimension_id}/options/{option_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_tag_option(
    dimension_id: uuid.UUID,
    option_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        await get_dam_contract_client().delete_tag_option(
            binding=binding,
            dimension_id=dimension_id,
            option_id=option_id,
            idempotency_key=idempotency_key,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/media/{media_id}/preview")
async def preview_media(
    media_id: uuid.UUID,
    request: Request,
    representation: str = Query("thumbnail", pattern="^(thumbnail|original)$"),
    db: AsyncSession = Depends(get_db),
):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_media_preview(
            binding=binding, media_id=media_id, representation=representation
        )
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


@router.delete("/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        await get_dam_contract_client().delete_media(
            binding=binding,
            media_id=media_id,
            idempotency_key=idempotency_key,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.patch("/media/{media_id}/scripts")
async def link_media_scripts(media_id: uuid.UUID, body: dict[str, Any], request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    idempotency_key = request.headers.get("Idempotency-Key")
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    script_ids = body.get("script_submission_ids")
    if not isinstance(script_ids, list):
        raise HTTPException(422, "REQUEST_INVALID")
    try:
        ids = [uuid.UUID(str(value)) for value in script_ids]
        result = await get_dam_contract_client().link_media_scripts(
            binding=binding, media_id=media_id, script_ids=ids, idempotency_key=idempotency_key
        )
        return {"data": {"media_file_id": media_id, "script_submission_ids": result}}
    except (ValueError, DamContractError) as exc:
        if isinstance(exc, DamContractError):
            raise _contract_http_error(exc) from exc
        raise HTTPException(422, "REQUEST_INVALID") from exc


@router.get("/review-tasks")
async def list_review_tasks(
    request: Request,
    db: AsyncSession = Depends(get_db),
    review_status: str | None = Query(None),
    target_type: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """浏览器审核列表代理；身份与 Workspace 仍由 Content Cookie 决定。"""
    binding = await _binding(db, request)
    query: dict[str, Any] = {"page": page, "page_size": page_size, "actor_id": str(binding.dam_actor_id)}
    if review_status:
        query["review_status"] = review_status
    if target_type:
        query["target_type"] = target_type
    try:
        return (await get_dam_contract_client().list_review_tasks(binding=binding, query=query)).model_dump(mode="json")
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/review-tasks/{task_id}")
async def get_review_task(task_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_review_task(binding=binding, task_id=task_id)
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.post("/review-tasks/{task_id}/review")
async def review_task(task_id: uuid.UUID, body: DamReviewCommand, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().review_task(
            binding=binding, task_id=task_id, action=body.action,
            expected_task_version=body.expected_task_version,
            reject_reason=body.reject_reason,
            review_comment=body.review_comment,
            actor_id=binding.dam_actor_id,
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/scripts")
async def list_published_scripts(request: Request, db: AsyncSession = Depends(get_db), page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    binding = await _binding(db, request)
    from sqlalchemy import func, select
    from sqlalchemy.orm import noload
    from app.api.publish import _dam_script_projection
    from app.models.publishing_job import PublishingJob
    from app.models.workspace import Workspace
    from app.schemas.dam_integration import DamListResponse, DamResponseMeta
    workspace = (await db.execute(select(Workspace).options(noload(Workspace.offers)).where(Workspace.id == binding.local_workspace_id))).scalar_one()
    query = select(PublishingJob).where(
        PublishingJob.workspace_id == binding.local_workspace_id,
        PublishingJob.approval_status == "confirmed",
        PublishingJob.payload_snapshot["review_mode"].as_string() == "dam_real",
        or_(
            PublishingJob.payload_snapshot["content_type"].as_string() == "script",
            PublishingJob.payload_snapshot["content_type"].as_string().like("script\\_%", escape="\\"),
        ),
        PublishingJob.snapshot_hash.is_not(None),
        PublishingJob.confirmed_at.is_not(None),
    )
    total = int((await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one())
    # Same total-order requirement as the publish jobs list: ``created_at`` can
    # tie across rows written in one batch, so ``id`` breaks the tie and keeps
    # OFFSET/LIMIT paging deterministic across identical requests.
    jobs = (await db.execute(query.order_by(PublishingJob.created_at.desc(), PublishingJob.id.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    data = [await _dam_script_projection(db, job=job, workspace=workspace) for job in jobs]
    return DamListResponse(data=data, total=total, page=page, page_size=page_size,
        meta=DamResponseMeta(request_id=uuid.uuid4(), correlation_id=uuid.uuid4(), contract_version="dam-content.v1")).model_dump(mode="json")


@router.get("/scripts/local")
async def list_local_scripts(request: Request, db: AsyncSession = Depends(get_db), page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), q: str | None = Query(None)):
    binding = await _binding(db, request)
    try:
        result = await get_dam_contract_client().list_local_scripts(binding=binding, query={"page": page, "page_size": page_size, **({"q": q} if q else {})})
        return result.model_dump(mode="json")
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc

@router.post("/scripts/local")
async def create_local_script(body: dict[str, Any], request: Request, db: AsyncSession = Depends(get_db), idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    binding = await _binding(db, request)
    if not idempotency_key: raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        result = await get_dam_contract_client().create_local_script(binding=binding, body=body, idempotency_key=idempotency_key)
        return result.model_dump(mode="json")
    except DamContractError as exc: raise _contract_http_error(exc) from exc

@router.patch("/scripts/local/{script_id}")
async def patch_local_script(script_id: uuid.UUID, body: dict[str, Any], request: Request, db: AsyncSession = Depends(get_db), idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    binding = await _binding(db, request)
    if not idempotency_key: raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        result = await get_dam_contract_client().patch_local_script(binding=binding, script_id=script_id, body=body, idempotency_key=idempotency_key)
        return result.model_dump(mode="json")
    except DamContractError as exc: raise _contract_http_error(exc) from exc

@router.delete("/scripts/local/{script_id}")
async def delete_local_script(script_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db), idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    binding = await _binding(db, request)
    if not idempotency_key: raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        result = await get_dam_contract_client().delete_local_script(binding=binding, script_id=script_id, idempotency_key=idempotency_key)
        return result.model_dump(mode="json")
    except DamContractError as exc: raise _contract_http_error(exc) from exc

@router.get("/scripts/{script_id}")
async def get_published_script(script_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    from sqlalchemy import select
    from sqlalchemy.orm import noload
    from app.api.publish import _dam_script_projection
    from app.models.publishing_job import PublishingJob
    from app.models.workspace import Workspace
    from app.schemas.dam_integration import DamResponseMeta
    job = await db.get(PublishingJob, script_id)
    if job is None or job.workspace_id != binding.local_workspace_id or job.approval_status != "confirmed":
        raise HTTPException(404, "RESOURCE_NOT_FOUND")
    workspace = (await db.execute(select(Workspace).options(noload(Workspace.offers)).where(Workspace.id == binding.local_workspace_id))).scalar_one()
    projection = await _dam_script_projection(db, job=job, workspace=workspace)
    return {"data": projection.model_dump(mode="json"), "meta": DamResponseMeta(request_id=uuid.uuid4(), correlation_id=uuid.uuid4(), contract_version="dam-content.v1").model_dump(mode="json")}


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
    query: dict[str, Any] = {"page": page, "page_size": page_size, "actor_id": str(binding.dam_actor_id)}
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


@router.patch("/videos/{video_id}")
async def patch_video(
    video_id: uuid.UUID,
    body: dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    payload = {key: body[key] for key in ("title",) if key in body}
    if not payload:
        raise HTTPException(422, "REQUEST_INVALID")
    try:
        data = await get_dam_contract_client().update_video(
            binding=binding, video_id=video_id, body=payload, idempotency_key=idempotency_key
        )
        return {"data": data.model_dump(mode="json")}
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc


@router.get("/videos/{video_id}/preview")
async def preview_video(video_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    binding = await _binding(db, request)
    try:
        data = await get_dam_contract_client().get_video_preview(binding=binding, video_id=video_id)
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


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(
    video_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    binding = await _binding(db, request)
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(400, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        await get_dam_contract_client().delete_video(
            binding=binding,
            video_id=video_id,
            idempotency_key=idempotency_key,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except DamContractError as exc:
        raise _contract_http_error(exc) from exc
