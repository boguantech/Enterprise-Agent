"""
成片管理路由。
旧: finishedvideos/urls.py + views.py
新: /api/v1/dam/videos/*

关键变化:
- 成片上传改为 UploadTask 模式（POST /videos/upload-tasks）
- 旧 presign + confirm 两步合并为统一 UploadTask 链路
- 审核接口路径和响应格式对齐新规范
"""
import uuid
from datetime import timedelta
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.auth import CurrentUser
from dependencies.permissions import is_owner_or_operator_or_admin, get_dam_role
from dependencies.service_auth import require_content_hmac_actor, store_safe_response
from config import settings
from integrations.oss_client import get_download_url, get_preview_url, get_video_snapshot_url, delete_file
from models.finished_video import FinishedVideo
from models.review_task import ReviewTask
from models.integration_outbox import IntegrationOutbox
from models.user import WorkspaceMember
from services.business_projection import actor_display_names
from schemas.common import ok, paginated
from integrations.contract import contract_ok, contract_page
from schemas.video import (
    FinishedVideoResponse,
    FinishedVideoPatchRequest,
    VideoDownloadResponse,
)

router = APIRouter(prefix="/videos", tags=["videos"])


def _build_video_visibility_conditions(current_user: CurrentUser, dam_role: str):
    """
    成片可见性规则：完全对齐脚本。
    - admin/operator：可看全部成片
    - editor：可看所有已通过成片 + 自己的未审核/驳回成片
    - copywriter/downloader：只能看已通过成片
    """
    if dam_role in {"dam_admin", "dam_operator"}:
        return None
    if dam_role == "dam_editor":
        return (FinishedVideo.review_status == "approved") | (FinishedVideo.uploaded_by == current_user.id)
    return FinishedVideo.review_status == "approved"


def _to_response(video: FinishedVideo) -> dict:
    data = FinishedVideoResponse.model_validate(video).model_dump()
    if video.storage_key:
        data["video_url"] = get_preview_url(video.storage_key)
        data["thumbnail_url"] = get_video_snapshot_url(video.storage_key)
    return data


def _contract_video_response(video: FinishedVideo, names: dict | None = None) -> dict:
    if (
        not video.source_script_submission_id
        or len(video.source_script_snapshot_hash or "") != 64
        or not video.review_task_id
    ):
        raise HTTPException(status_code=409, detail="SOURCE_SCRIPT_UNVERIFIED")
    if not video.etag or not (video.checksum or video.etag):
        raise HTTPException(status_code=409, detail="STORAGE_METADATA_UNVERIFIED")
    return {
        "id": video.id,
        "workspace_id": video.workspace_id,
        "title": video.title,
        "original_filename": video.original_filename or video.title,
        "mime_type": video.mime_type or "video/mp4",
        "file_size": int(video.file_size or 0),
        "checksum": video.checksum or f"etag:{video.etag}",
        "etag": video.etag,
        "source_script_submission_id": video.source_script_submission_id,
        "source_script_snapshot_hash": video.source_script_snapshot_hash,
        "review_task_id": video.review_task_id,
        "review_status": video.review_status,
        "availability": video.availability or "available",
        "resource_version": int(video.resource_version or 1),
        "reviewed_at": video.reviewed_at,
        "created_at": video.created_at,
        "updated_at": video.updated_at,
        "uploaded_by": getattr(video, "uploaded_by", None),
        "uploader_name": (names or {}).get(getattr(video, "uploaded_by", None)),
        "reviewer_name": (names or {}).get(getattr(video, "reviewed_by", None)),
    }


@router.get(
    "",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def list_videos(
    workspace_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    review_status: str | None = Query(None),
    uploader_id: uuid.UUID | None = Query(None),
    script_id: uuid.UUID | None = Query(None),
    source_script_submission_id: uuid.UUID | None = Query(None),
    availability: str | None = Query(None),
    updated_after: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    成片列表。
    旧: FinishedVideoListCreateView.get_queryset()
    非 admin/operator 只能看自己的 + 已通过的。
    """
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    conditions = [
        FinishedVideo.workspace_id == workspace_id,
        FinishedVideo.availability == (availability or "available"),
    ]
    visibility_condition = _build_video_visibility_conditions(current_user, dam_role)
    if visibility_condition is not None:
        conditions.append(visibility_condition)
    if review_status:
        conditions.append(FinishedVideo.review_status == review_status)

    if uploader_id:
        conditions.append(FinishedVideo.uploaded_by == uploader_id)
    if script_id or source_script_submission_id:
        conditions.append(FinishedVideo.source_script_submission_id == (source_script_submission_id or script_id))
    if updated_after:
        conditions.append(FinishedVideo.updated_at > updated_after)

    total_result = await db.execute(
        select(func.count()).select_from(FinishedVideo).where(and_(*conditions))
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(FinishedVideo)
        .where(and_(*conditions))
        .order_by(FinishedVideo.updated_at.desc(), FinishedVideo.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = result.scalars().all()
    names = await actor_display_names(db, [actor for v in items for actor in (v.uploaded_by, v.reviewed_by)])
    return contract_page([_contract_video_response(v, names) for v in items], total, page, page_size)


@router.get(
    "/{video_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_video(
    workspace_id: uuid.UUID,
    video_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """成片详情。旧: FinishedVideoDetailView.get()"""
    result = await db.execute(
        select(FinishedVideo).where(
            FinishedVideo.id == video_id,
            FinishedVideo.workspace_id == workspace_id,
        )
    )
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=404, detail="Finished video not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    visibility_condition = _build_video_visibility_conditions(current_user, dam_role)
    if visibility_condition is not None and video.review_status != "approved" and video.uploaded_by != current_user.id:
        raise HTTPException(status_code=404, detail="Finished video not found")

    if video.availability != "available":
        raise HTTPException(status_code=404, detail="Finished video not found")
    names = await actor_display_names(db, [video.uploaded_by, video.reviewed_by])
    return contract_ok(_contract_video_response(video, names))


@router.get(
    "/{video_id}/preview",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def preview_video(
    workspace_id: uuid.UUID,
    video_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Inline preview for a video the caller is allowed to see, including pending review."""
    result = await db.execute(
        select(FinishedVideo).where(
            FinishedVideo.id == video_id,
            FinishedVideo.workspace_id == workspace_id,
        )
    )
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=404, detail="Finished video not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)
    if (
        dam_role not in {"dam_admin", "dam_operator"}
        and video.review_status != "approved"
        and video.uploaded_by != current_user.id
    ):
        raise HTTPException(status_code=404, detail="Finished video not found")
    if video.availability != "available":
        raise HTTPException(status_code=409, detail="SOURCE_UNAVAILABLE")

    url = get_preview_url(video.storage_key)
    if url is None:
        raise HTTPException(status_code=503, detail="PREVIEW_PROVIDER_UNAVAILABLE")
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=3600)
    return contract_ok({
        "resource_id": video.id,
        "resource_version": int(video.resource_version or 1),
        "url": url,
        "expires_at": expires_at,
        "content_disposition": "inline",
        "mime_type": video.mime_type or "video/mp4",
    })


@router.patch(
    "/{video_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def patch_video(
    workspace_id: uuid.UUID,
    video_id: uuid.UUID,
    body: FinishedVideoPatchRequest,
    current_user: CurrentUser,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    更新成片信息。
    旧: FinishedVideoDetailView.update()
    规则:
    - editor 只能改自己的且未通过审核的
    - 标题/描述是展示元数据，已通过也可改
    - 文件本体与来源脚本快照不可换
    - 驳回后修改自动重置为 pending_review
    """
    if getattr(request.state, "replay_response", None) is not None:
        return request.state.replay_response
    result = await db.execute(
        select(FinishedVideo).where(
            FinishedVideo.id == video_id,
            FinishedVideo.workspace_id == workspace_id,
        )
    )
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=404, detail="Finished video not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    if not is_owner_or_operator_or_admin(video.uploaded_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to modify this video")

    # Title/description are presentation metadata; editing them does not
    # invalidate an approval. The media bytes and the source-script snapshot
    # stay immutable, so an approved deliverable remains the same asset.

    changed = any(value is not None for value in (body.title, body.description, body.script_id))

    if body.title is not None:
        video.title = body.title
    if body.description is not None:
        video.description = body.description
    if body.script_id is not None:
        if video.source_script_submission_id is None or body.script_id != video.source_script_submission_id:
            raise HTTPException(status_code=409, detail="SOURCE_SCRIPT_IMMUTABLE")

    # 驳回后修改自动重置为 pending_review
    if video.review_status == "rejected" and changed:
        video.review_status = "pending_review"
        video.reject_reason = ""
        video.resource_version = (video.resource_version or 1) + 1
        task_result = await db.execute(select(ReviewTask).where(ReviewTask.workspace_id == workspace_id, ReviewTask.target_type == "finished_video", ReviewTask.target_id == video.id).order_by(ReviewTask.updated_at.desc()))
        task = task_result.scalars().first()
        if task is not None:
            task.status = "pending_review"
            task.task_version = (task.task_version or 1) + 1
            task.resource_version = (task.resource_version or 1) + 1
            task.review_comment = ""
            task.reject_reason = ""
            task.reviewer_id = None
            task.reviewed_at = None

    await db.commit()
    await db.refresh(video)
    response = contract_ok(_contract_video_response(video))
    store_safe_response(request, status_code=200, response=response)
    return response


@router.delete(
    "/{video_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def delete_video(
    workspace_id: uuid.UUID,
    video_id: uuid.UUID,
    current_user: CurrentUser,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    删除成片。
    旧: FinishedVideoDetailView.destroy()
    规则: owner 可删（已通过除外），dam_admin 可删任意
    """
    if getattr(request.state, "replay_response", None) is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    result = await db.execute(
        select(FinishedVideo).where(
            FinishedVideo.id == video_id,
            FinishedVideo.workspace_id == workspace_id,
        )
    )
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=404, detail="Finished video not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    if not is_owner_or_operator_or_admin(video.uploaded_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to delete this video")

    linked_tasks_result = await db.execute(
        select(ReviewTask).where(
            ReviewTask.workspace_id == workspace_id,
            ReviewTask.target_type == "finished_video",
            ReviewTask.target_id == video.id,
        )
    )
    linked_tasks = linked_tasks_result.scalars().all()
    for task in linked_tasks:
        if task.status == "approved" and dam_role not in {"dam_admin", "dam_operator"}:
            raise HTTPException(status_code=403, detail="Cannot delete an approved video")
        await db.delete(task)

    storage_key = video.storage_key
    video.availability = "deleted"
    video.resource_version = (video.resource_version or 1) + 1
    event_id = uuid.uuid4()
    occurred_at = datetime.now(timezone.utc)
    actor_id = current_user.id
    db.add(IntegrationOutbox(
        event_id=event_id,
        event_type="video.deleted",
        workspace_id=workspace_id,
        aggregate_type="finished_video",
        aggregate_id=video.id,
        aggregate_version=video.resource_version,
        payload_json={
            "contract_version": "dam-content.v1",
            "event_id": str(event_id),
            "correlation_id": str(uuid.uuid4()),
            "event_type": "video.deleted",
            "workspace_id": str(workspace_id), "aggregate_type": "finished_video",
            "aggregate_id": str(video.id), "resource_version": video.resource_version,
            "data": {"availability": "deleted", "reason_code": "user_deleted"},
            "occurred_at": occurred_at.isoformat(),
            "actor": {
                "actor_id": str(actor_id),
                "actor_type": "user",
                "origin_domain": "dam",
                "workspace_id": str(workspace_id),
                "role_snapshot": dam_role,
                "origin_actor_id": str(actor_id),
            },
        },
    ))
    await db.commit()

    if storage_key:
        delete_file(storage_key)
    store_safe_response(request, status_code=status.HTTP_204_NO_CONTENT, response={})


# ``GET /{video_id}/review-task`` was removed by
# ``close-content-unwired-surface-gaps`` (removed requirement
# "Finished-video review task is queryable per video"): no caller in any
# surface. Per-video review state is still surfaced inline by the list
# route above; review submission stays on ``routers/review_tasks.py``.


@router.get(
    "/{video_id}/download",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def download_video(
    workspace_id: uuid.UUID,
    video_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """获取成片下载地址。"""
    result = await db.execute(
        select(FinishedVideo).where(
            FinishedVideo.id == video_id,
            FinishedVideo.workspace_id == workspace_id,
        )
    )
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=404, detail="Finished video not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    if dam_role not in {"dam_admin", "dam_operator"}:
        if video.review_status != "approved" and video.uploaded_by != current_user.id:
            raise HTTPException(status_code=404, detail="Finished video not found")

    if video.review_status != "approved" or video.availability != "available":
        raise HTTPException(status_code=409, detail="SOURCE_UNAVAILABLE")
    filename = video.original_filename or video.title or "video"
    url = get_download_url(video.storage_key, filename, expire_seconds=min(settings.MEDIA_DOWNLOAD_EXPIRE_SECONDS, 3600))
    if url is None:
        raise HTTPException(status_code=503, detail="Download not available")

    from datetime import datetime, timezone
    return contract_ok({
        "resource_id": video.id,
        "resource_version": int(video.resource_version or 1),
        "url": url,
        "expires_at": datetime.now(timezone.utc) + timedelta(seconds=min(settings.MEDIA_DOWNLOAD_EXPIRE_SECONDS, 3600)),
        "content_disposition": "inline",
        "mime_type": video.mime_type or "video/mp4",
    })
