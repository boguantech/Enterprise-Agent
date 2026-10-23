"""
素材管理路由。
旧: files/urls.py + FileListView / FileDetailView / FileDownloadView 等
新: /api/v1/dam/media/*
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from config import settings
from dependencies.auth import CurrentUser
from dependencies.permissions import is_owner_or_admin, get_dam_role
from dependencies.service_auth import require_content_hmac_actor, require_content_hmac_actor_body, store_safe_response
from integrations.oss_client import get_download_url, get_preview_url, delete_file
from models.media_file import MediaFile, MediaTag, TagOption, TagDimension
from models.upload_task import UploadTask
from models.integration_outbox import IntegrationOutbox
from models.user import WorkspaceMember
from integrations.contract import CONTRACT_VERSION, contract_ok, contract_page
from schemas.media import (
    MediaFilePatchRequest,
    MediaTagUpdateRequest,
    MediaScriptLinkRequest,
    MediaDownloadResponse,
    MediaScriptLinkResponse,
    MediaBatchDownloadRequest,
)
from services import media_service

router = APIRouter(prefix="/media", tags=["media"])


def _lifecycle_event(
    *,
    event_id: uuid.UUID,
    event_type: str,
    workspace_id: uuid.UUID,
    aggregate_id: uuid.UUID,
    resource_version: int,
    actor_id: uuid.UUID,
    role_snapshot: str,
    data: dict,
) -> dict:
    """Build the canonical ``dam-content.v1`` lifecycle envelope for a media file.

    Content validates every outbox payload with ``DamLifecycleEventRequest``
    (``extra="forbid"``); a payload missing any envelope field is rejected on
    first delivery and dead-lettered. Single-sourcing the envelope here is what
    keeps the media lifecycle writers from drifting apart.
    """
    return {
        "contract_version": CONTRACT_VERSION,
        "event_id": str(event_id),
        "correlation_id": str(uuid.uuid4()),
        "event_type": event_type,
        "workspace_id": str(workspace_id),
        "aggregate_type": "media_file",
        "aggregate_id": str(aggregate_id),
        "resource_version": resource_version,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "data": data,
        "actor": {
            "actor_id": str(actor_id),
            "actor_type": "user",
            "origin_domain": "dam",
            "workspace_id": str(workspace_id),
            "role_snapshot": role_snapshot,
            "origin_actor_id": str(actor_id),
        },
    }


@router.post(
    "/batch-download-link",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def batch_download_link(
    workspace_id: uuid.UUID,
    body: MediaBatchDownloadRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """批量下载合同入口；无真实 OSS 时明确拒绝，不创建伪任务/URL。"""
    result = await db.execute(
        select(MediaFile.id, MediaFile.availability).where(
            MediaFile.workspace_id == workspace_id,
            MediaFile.id.in_(body.media_ids),
        )
    )
    rows = result.all()
    if len(rows) != len(set(body.media_ids)):
        raise HTTPException(status_code=404, detail="Media file not found")
    if any(availability != "available" for _, availability in rows):
        raise HTTPException(status_code=409, detail="SOURCE_UNAVAILABLE")
    if settings.STORAGE_BACKEND.strip().lower() not in {"s3", "oss"}:
        raise HTTPException(status_code=503, detail="STORAGE_PROVIDER_UNAVAILABLE")
    raise HTTPException(status_code=503, detail="BATCH_DOWNLOAD_PROVIDER_UNAVAILABLE")


def _contract_media_response(media: MediaFile, script_ids: list[uuid.UUID]) -> dict:
    """D-03/D-04 allowlist projection; never expose storage keys or URLs."""
    tags = []
    for tag in (media.tags or []):
        if tag.tag_option is None:
            if tag.tag_text:
                tags.append({"id": tag.id, "value": tag.tag_text, "dimension_id": None,
                             "dimension_name": None, "source": tag.source, "confidence": tag.confidence})
            continue
        tags.append({
            "id": tag.id,
            "value": tag.tag_option.value,
            "dimension_id": tag.tag_option.dimension_id,
            "dimension_name": tag.tag_option.dimension_name,
            "source": tag.source,
            "confidence": tag.confidence,
        })
    etag = media.etag
    checksum = media.checksum or (f"etag:{etag}" if etag else "")
    if not checksum or not etag:
        raise HTTPException(status_code=409, detail="STORAGE_METADATA_UNVERIFIED")
    file_type = media.file_type if media.file_type in {"image", "video", "document"} else "document"
    return {
        "id": media.id,
        "workspace_id": media.workspace_id,
        "title": media.title,
        "original_filename": media.original_filename or media.title,
        "folder_name": media.folder_name,
        "file_type": file_type,
        "mime_type": media.mime_type or "application/octet-stream",
        "file_size": int(media.file_size or 0),
        "checksum": checksum,
        "etag": etag,
        "resource_version": int(media.resource_version or 1),
        "availability": media.availability or "available",
        "tags": tags,
        "custom_tags": list(media.custom_tags or []),
        "script_submission_ids": script_ids,
        "created_at": media.created_at,
        "updated_at": media.updated_at,
    }


@router.get(
    "",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def list_media(
    workspace_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    type: str | None = Query(None),
    script_id: uuid.UUID | None = Query(None),
    uploader_id: uuid.UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    q: str | None = Query(None),
    folder_name: str | None = Query(None),
    availability: str | None = Query(None),
    updated_after: datetime | None = Query(None),
    script_submission_id: uuid.UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    素材列表，支持筛选。
    旧: GET /api/files/   FileListView
    新: GET /api/v1/dam/media
    """
    conditions = [MediaFile.workspace_id == workspace_id]

    if type:
        conditions.append(MediaFile.file_type == type)
    if uploader_id:
        conditions.append(MediaFile.uploaded_by == uploader_id)
    if folder_name is not None:
        conditions.append(MediaFile.folder_name == folder_name)
    if date_from:
        conditions.append(func.date(MediaFile.created_at) >= date_from)
    if date_to:
        conditions.append(func.date(MediaFile.created_at) <= date_to)
    if q:
        conditions.append(MediaFile.title.ilike(f"%{q}%"))

    if script_id or script_submission_id:
        source_id = script_submission_id or script_id
        conditions.append(
            MediaFile.id.in_(
                select(media_service.MediaScriptRelation.media_file_id).where(
                    media_service.MediaScriptRelation.workspace_id == workspace_id,
                    media_service.MediaScriptRelation.source_id == source_id,
                )
            )
        )
    if availability:
        conditions.append(MediaFile.availability == availability)
    else:
        conditions.append(MediaFile.availability != "deleted")
    if updated_after:
        conditions.append(MediaFile.updated_at > updated_after)

    total_result = await db.execute(
        select(func.count()).select_from(MediaFile).where(and_(*conditions))
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(MediaFile)
        .options(
            selectinload(MediaFile.tags)
            .selectinload(MediaTag.tag_option)
            .selectinload(TagOption.dimension)
        )
        .where(and_(*conditions))
        .order_by(MediaFile.updated_at.desc(), MediaFile.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = result.scalars().all()

    data = []
    for media in items:
        item = _contract_media_response(media, await media_service.list_media_script_ids(db, media.id))
        data.append(item)
    return contract_page(data, total, page, page_size)


@router.get(
    "/{media_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_media(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """素材详情。旧: GET /api/files/{pk}/"""
    result = await db.execute(
        select(MediaFile)
        .options(
            selectinload(MediaFile.tags)
            .selectinload(MediaTag.tag_option)
            .selectinload(TagOption.dimension)
        )
        .where(
            MediaFile.id == media_id,
            MediaFile.workspace_id == workspace_id,
        )
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    return contract_ok(_contract_media_response(media, await media_service.list_media_script_ids(db, media.id)))


@router.patch(
    "/{media_id}/scripts",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor_body("dam_editor"))],
)
async def patch_media_scripts(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    body: MediaScriptLinkRequest,
    request: Request,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    effective_user_id = current_user.id
    if body.actor_id is not None and body.actor_id != current_user.id:
        raise HTTPException(status_code=403, detail="ACTOR_BINDING_MISMATCH")
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    result = await db.execute(
        select(MediaFile).where(MediaFile.id == media_id, MediaFile.workspace_id == workspace_id)
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    if not is_owner_or_admin(media.uploaded_by, effective_user_id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to modify this media file")

    try:
        await media_service.update_media_scripts(
            db, media, body.script_submission_ids, actor_id=effective_user_id
        )
    except ValueError as exc:
        code = str(exc)
        if code == "script_workspace_mismatch":
            raise HTTPException(status_code=403, detail="Script is not available in this workspace") from exc
        if code == "script_not_confirmed":
            raise HTTPException(status_code=409, detail="Only confirmed scripts can be linked") from exc
        raise HTTPException(status_code=502, detail="Content script contract is unavailable") from exc
    script_ids = await media_service.list_media_script_ids(db, media.id)
    response = contract_ok(MediaScriptLinkResponse(media_file_id=media.id, script_submission_ids=script_ids).model_dump())
    store_safe_response(request, status_code=200, response=response)
    await db.commit()
    return response


@router.patch(
    "/{media_id}/tags",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def patch_media_tags(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    body: MediaTagUpdateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(MediaFile)
        .options(
            selectinload(MediaFile.tags)
            .selectinload(MediaTag.tag_option)
            .selectinload(TagOption.dimension)
        )
        .where(MediaFile.id == media_id, MediaFile.workspace_id == workspace_id)
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)
    if not is_owner_or_admin(media.uploaded_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to modify this media file")
    try:
        await media_service.update_media_tags(db, media, body.tag_option_ids, body.city)
        media.resource_version = (media.resource_version or 1) + 1
        tags_event_id = uuid.uuid4()
        db.add(IntegrationOutbox(
            event_id=tags_event_id, event_type="media.tags_changed", workspace_id=workspace_id,
            aggregate_type="media_file", aggregate_id=media.id,
            aggregate_version=media.resource_version,
            payload_json=_lifecycle_event(
                event_id=tags_event_id,
                event_type="media.tags_changed",
                workspace_id=workspace_id,
                aggregate_id=media.id,
                resource_version=media.resource_version,
                actor_id=current_user.id,
                role_snapshot=dam_role,
                data={},
            ),
        ))
    except Exception as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Invalid tag selection") from exc
    await db.commit()
    await db.refresh(media)
    return contract_ok(_contract_media_response(media, await media_service.list_media_script_ids(db, media.id)))


@router.patch(
    "/{media_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def patch_media(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    body: MediaFilePatchRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    更新素材标题/备注/自定义标签。
    旧: FileDetailView.patch()
    """
    result = await db.execute(
        select(MediaFile)
        .options(
            selectinload(MediaFile.tags)
            .selectinload(MediaTag.tag_option)
            .selectinload(TagOption.dimension)
        )
        .where(
            MediaFile.id == media_id,
            MediaFile.workspace_id == workspace_id,
        )
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")

    # 权限: owner 或 admin/operator
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    if not is_owner_or_admin(media.uploaded_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to modify this media file")

    changed = any(value is not None for value in (body.title, body.note, body.custom_tags))
    if body.title is not None:
        media.title = body.title
    if body.note is not None:
        media.note = body.note
    if body.custom_tags is not None:
        media.custom_tags = body.custom_tags
    if changed:
        media.resource_version = (media.resource_version or 1) + 1
        event_id = uuid.uuid4()
        db.add(IntegrationOutbox(
            event_id=event_id,
            event_type="media.tags_changed",
            workspace_id=workspace_id,
            aggregate_type="media_file",
            aggregate_id=media.id,
            aggregate_version=media.resource_version,
            payload_json=_lifecycle_event(
                event_id=event_id,
                event_type="media.tags_changed",
                workspace_id=workspace_id,
                aggregate_id=media.id,
                resource_version=media.resource_version,
                actor_id=current_user.id,
                role_snapshot=dam_role,
                data={},
            ),
        ))

    await db.commit()
    await db.refresh(media)
    return contract_ok(_contract_media_response(media, await media_service.list_media_script_ids(db, media.id)))


@router.delete(
    "/{media_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def delete_media(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    current_user: CurrentUser,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    删除素材（同时删除 OSS 对象）。
    旧: FileDetailView.destroy()
    权限: owner 或 dam_admin
    """
    if getattr(request.state, "replay_response", None) is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    result = await db.execute(
        select(MediaFile).where(
            MediaFile.id == media_id,
            MediaFile.workspace_id == workspace_id,
        )
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    if not is_owner_or_admin(media.uploaded_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to delete this media file")

    storage_key = media.storage_key

    linked_tasks_result = await db.execute(
        select(UploadTask).where(
            UploadTask.media_file_id == media.id,
            UploadTask.workspace_id == workspace_id,
        )
    )
    linked_tasks = linked_tasks_result.scalars().all()
    for task in linked_tasks:
        task.media_file_id = None

    media.availability = "deleted"
    media.resource_version = (media.resource_version or 1) + 1
    delete_event_id = uuid.uuid4()
    db.add(IntegrationOutbox(
        event_id=delete_event_id, event_type="media.deleted", workspace_id=workspace_id,
        aggregate_type="media_file", aggregate_id=media.id,
        aggregate_version=media.resource_version,
        payload_json=_lifecycle_event(
            event_id=delete_event_id,
            event_type="media.deleted",
            workspace_id=workspace_id,
            aggregate_id=media.id,
            resource_version=media.resource_version,
            actor_id=current_user.id,
            role_snapshot=dam_role,
            data={"availability": "deleted", "reason_code": "user_deleted"},
        ),
    ))
    await db.commit()

    if storage_key:
        delete_file(storage_key)
    store_safe_response(request, status_code=status.HTTP_204_NO_CONTENT, response={})


@router.get(
    "/{media_id}/preview",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def preview_media(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """图片素材的短时内联预览。视频没有现成封面，不在这里签发整段视频。"""
    result = await db.execute(
        select(MediaFile).where(
            MediaFile.id == media_id,
            MediaFile.workspace_id == workspace_id,
        )
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    if media.availability != "available":
        raise HTTPException(status_code=409, detail="SOURCE_UNAVAILABLE")
    if media.file_type not in {"image", "video"}:
        raise HTTPException(status_code=409, detail="PREVIEW_UNAVAILABLE")
    # An image always has a usable inline preview: fall back to the original
    # object when the thumbnail was never generated (legacy imports). A video
    # without a cover has no preview here; playback uses the video preview
    # contract instead of the full object.
    preview_key = media.thumbnail_key or (media.storage_key if media.file_type == "image" else None)
    if not preview_key:
        raise HTTPException(status_code=409, detail="PREVIEW_UNAVAILABLE")
    url = get_preview_url(preview_key)
    if url is None:
        raise HTTPException(status_code=503, detail="PREVIEW_PROVIDER_UNAVAILABLE")
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=3600)
    return contract_ok({
        "resource_id": media.id,
        "resource_version": int(media.resource_version or 1),
        "url": url,
        "expires_at": expires_at,
        "content_disposition": "inline",
        "mime_type": media.mime_type or "application/octet-stream",
    })


@router.get(
    "/{media_id}/download",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def download_media(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    audience: str = Query("browser", pattern="^(browser|service)$"),
):
    """
    获取素材下载地址（预签名临时 URL）。
    旧: GET /api/files/{pk}/download/   FileDownloadView
    新: GET /api/v1/dam/media/{id}/download
    """
    result = await db.execute(
        select(MediaFile).where(
            MediaFile.id == media_id,
            MediaFile.workspace_id == workspace_id,
        )
    )
    media = result.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")

    if media.availability != "available":
        raise HTTPException(status_code=409, detail="SOURCE_UNAVAILABLE")
    filename = media.original_filename or media.title or "file"
    url = get_download_url(
        media.storage_key,
        filename,
        expire_seconds=min(settings.MEDIA_DOWNLOAD_EXPIRE_SECONDS, 3600),
        public=audience == "browser",
    )
    if url is None:
        raise HTTPException(status_code=503, detail="Download not available in current storage mode")

    expires_at = datetime.now(timezone.utc) + timedelta(seconds=min(settings.MEDIA_DOWNLOAD_EXPIRE_SECONDS, 3600))
    return contract_ok({
        "resource_id": media.id,
        "resource_version": int(media.resource_version or 1),
        "url": url,
        "expires_at": expires_at,
        "content_disposition": "inline",
        "mime_type": media.mime_type or "application/octet-stream",
    })


@router.get(
    "/{media_id}/ai-tags",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_media_ai_tags(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """读取素材的 AI 视觉打标结果（复用既有 ai_tag_* 事实，不新增状态）。"""
    media = (
        await db.execute(
            select(MediaFile).where(
                MediaFile.id == media_id,
                MediaFile.workspace_id == workspace_id,
            )
        )
    ).scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    task = (
        await db.get(UploadTask, media.upload_task_id)
        if media.upload_task_id is not None
        else None
    )
    if task is None or task.workspace_id != workspace_id:
        return contract_ok({
            "media_file_id": media.id,
            "status": "not_requested",
            "attempts": 0,
            "error": "",
        })
    return contract_ok({
        "media_file_id": media.id,
        "status": task.ai_tag_status,
        "attempts": int(task.ai_tag_attempts or 0),
        "error": task.ai_tag_error or "",
    })


@router.post(
    "/{media_id}/ai-tags/retry",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def retry_media_ai_tags(
    workspace_id: uuid.UUID,
    media_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """把关联上传任务退回 pending，由既有 worker 领取重跑（不新增队列/任务类型）。"""
    media = (
        await db.execute(
            select(MediaFile).where(
                MediaFile.id == media_id,
                MediaFile.workspace_id == workspace_id,
            )
        )
    ).scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    if media.availability != "available":
        raise HTTPException(status_code=409, detail="SOURCE_UNAVAILABLE")
    if media.upload_task_id is None:
        raise HTTPException(status_code=409, detail="AI_TAGGING_NOT_REQUESTED")
    task = await db.get(UploadTask, media.upload_task_id)
    if task is None or task.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Upload task not found")
    if task.status != "ready":
        raise HTTPException(status_code=409, detail="UPLOAD_TASK_NOT_READY")
    if task.ai_tag_status == "running":
        raise HTTPException(status_code=409, detail="AI_TAGGING_IN_PROGRESS")
    task.ai_tag_status = "pending"
    task.ai_tag_attempts = 0
    task.ai_tag_error = ""
    task.lease_token = None
    task.lease_expires_at = None
    await db.commit()
    return contract_ok({
        "media_file_id": media.id,
        "status": task.ai_tag_status,
        "attempts": 0,
        "error": "",
    })
