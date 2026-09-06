from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep, get_db
from app.application.account_context_service import (
    ensure_creation_access,
    ensure_offer_access,
    get_request_user,
    resolve_request_workspace_scope,
)
from app.application.quota_service import (
    create_content_audit_record,
    create_usage_event,
    enforce_quota,
    finalize_usage_event,
    summarize_text_payload,
)
from app.models.video_generation_job import VideoGenerationJob
from app.application.video_service import (
    create_video_job,
    delete_video_job,
    get_video_job,
    list_all_videos,
    list_video_jobs_for_creation,
)
from app.schemas.common import PaginatedResponse
from app.schemas.video import (
    VideoGenerateRequest,
    VideoJobResponse,
    VideoJobWithCreationResponse,
)

# Two routers because the resource sits under two prefixes:
#   POST/GET /api/v1/creations/{creation_id}/videos     (collection per creation)
#   GET/DELETE /api/v1/videos/{video_id}                (single job)

creations_videos_router = APIRouter(
    prefix="/creations/{creation_id}/videos",
    tags=["videos"],
)


async def _ensure_video_job_access(
    db: AsyncSession,
    request: Request,
    video_id: uuid.UUID,
) -> VideoGenerationJob:
    job = await db.get(VideoGenerationJob, video_id)
    if not job:
        raise HTTPException(status_code=404, detail="Video job not found")
    await ensure_creation_access(db, request, job.creation_id)
    return job


@creations_videos_router.post("", response_model=VideoJobResponse, status_code=201)
async def create_for_creation(
    creation_id: uuid.UUID,
    data: VideoGenerateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    user = await get_request_user(db, request)
    await enforce_quota(db, user=user, capability="avatar_video", request_units=1)
    usage_event = await create_usage_event(
        db,
        user=user,
        workspace_id=user.workspace_id if user else None,
        capability="avatar_video",
        provider_code=data.provider_config_id or "preset",
        request_units=1,
        object_type="video_generation_job",
        detail_json={"creation_id": str(creation_id)},
    )
    try:
        job = await create_video_job(db, creation_id, data)
        await finalize_usage_event(
            db,
            usage_event,
            status="processing" if job.status in {"pending", "processing"} else job.status,
            output_units=1,
        )
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="avatar_video",
            object_type="video_generation_job",
            object_id=uuid.UUID(job.id),
            status=job.status,
            request_summary=summarize_text_payload(data.script),
            output_summary=job.video_url or job.status,
        )
        return job
    except Exception as exc:
        await finalize_usage_event(
            db,
            usage_event,
            status="failed",
            error_code=getattr(exc, "code", "VIDEO_CREATE_FAILED"),
            error_message=str(exc),
        )
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="avatar_video",
            object_type="video_generation_job",
            status="failed",
            request_summary=summarize_text_payload(data.script),
            output_summary=str(exc),
        )
        raise


@creations_videos_router.get("", response_model=list[VideoJobResponse])
async def list_for_creation(
    creation_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    return await list_video_jobs_for_creation(db, creation_id)


videos_router = APIRouter(prefix="/videos", tags=["videos"])


@videos_router.get("", response_model=PaginatedResponse[VideoJobWithCreationResponse])
async def list_videos(
    pagination: PaginationDep,
    request: Request,
    status: str | None = Query(None, description="Filter by status"),
    provider: str | None = Query(None, description="Filter by provider name"),
    offer_id: uuid.UUID | None = Query(None, description="Filter by offer (product)"),
    db: AsyncSession = Depends(get_db),
):
    """Cross-creation video listing for the Video Studio page."""
    user = await get_request_user(db, request)
    workspace_scope = await resolve_request_workspace_scope(db, request, allow_admin_all=True)
    if offer_id:
        await ensure_offer_access(db, request, offer_id)
    items, total = await list_all_videos(
        db,
        workspace_id=workspace_scope,
        status=status,
        provider=provider,
        offer_id=offer_id,
        **pagination,
    )
    return PaginatedResponse(items=items, total=total, **pagination)


@videos_router.get("/{video_id}", response_model=VideoJobResponse)
async def get_video(
    video_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Get a video job. Triggers a lazy refresh from the provider if non-terminal."""
    await _ensure_video_job_access(db, request, video_id)
    return await get_video_job(db, video_id)


@videos_router.delete("/{video_id}", status_code=204)
async def delete_video(
    video_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Delete the local job row. Does NOT delete the remote video on the provider."""
    await _ensure_video_job_access(db, request, video_id)
    await delete_video_job(db, video_id)
