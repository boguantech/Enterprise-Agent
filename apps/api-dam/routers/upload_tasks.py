"""
上传任务路由。
旧: files/urls.py + files/views.py UploadTask* Views + FileListView
新: /api/v1/dam/upload-tasks/*
"""
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from dependencies.auth import CurrentUser

from dependencies.service_auth import require_content_hmac_actor, require_content_hmac_actor_body, store_safe_response
from integrations.contract import contract_ok, redact_log_value
from schemas.common import ok
from schemas.upload_task import (
    UploadTaskCreateRequest,
    UploadTaskCreateResponse,
    UploadTaskConfirmResponse,
    UploadTaskResponse,
)
from services import upload_task_service as svc
from config import settings
from models.upload_task import UploadTask
from integrations.oss_client import get_oss_presign_post

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/upload-tasks", tags=["upload-tasks"])


@router.post(
    "",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_content_hmac_actor_body("dam_editor"))],
)
async def create_upload_task(
    workspace_id: uuid.UUID,
    body: UploadTaskCreateRequest,
    request: Request,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Step 1: 创建上传任务，返回 storage_key + OSS 直传策略。
    旧: POST /api/files/upload-tasks/
    新: POST /api/v1/dam/upload-tasks
    """
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    upload_user_id = body.actor_id or current_user.id
    if upload_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="ACTOR_BINDING_MISMATCH")
    task, policy = await svc.create_upload_task(
        db=db,
        workspace_id=workspace_id,
        user_id=upload_user_id,
        data=body,
    )
    from integrations.contract import contract_ok
    response = contract_ok(
        UploadTaskCreateResponse(
            task_id=task.id,
            status=task.status,
            storage_key=task.storage_key,
            expire_at=task.expire_at,
            **policy,
        ).model_dump()
    )
    store_safe_response(request, status_code=201, response=response)
    await db.commit()
    return response


@router.get(
    "/{task_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_upload_task(
    workspace_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Step 3 (轮询): 查询上传任务状态。
    旧: GET /api/files/upload-tasks/{pk}/
    新: GET /api/v1/dam/upload-tasks/{id}
    """
    owner_id = None
    task = await svc.get_upload_task(db, task_id, owner_id, workspace_id=workspace_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Upload task not found")
    return contract_ok(UploadTaskResponse.model_validate(task).model_dump())


@router.post(
    "/{task_id}/confirm",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def confirm_upload_task(
    request: Request,
    workspace_id: uuid.UUID,
    task_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Step 4 (前端主动 confirm): OSS 上传完成后手动确认落库。
    所有环境均通过此接口完成 provider-neutral 对象确认。
    旧: POST /api/files/upload-tasks/{pk}/confirm/
    新: POST /api/v1/dam/upload-tasks/{id}/confirm
    """
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    existing = await db.get(UploadTask, task_id)
    if existing is None or existing.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Upload task not found")
    actor_id = request.state.actor_id
    if existing.uploaded_by != actor_id:
        raise HTTPException(status_code=403, detail="ACTOR_BINDING_MISMATCH")
    try:
        owner_id = None
        detail, resource_id = await svc.confirm_upload_task(db, task_id, owner_id, workspace_id=workspace_id)
    except ValueError as e:
        msg = str(e)
        if msg == "task_not_found":
            raise HTTPException(status_code=404, detail="Upload task not found")
        if msg.startswith("task_status_conflict"):
            raise HTTPException(status_code=409, detail=f"Task status conflict: {msg.split(':',1)[-1]}")
        if msg == "oss_object_missing":
            raise HTTPException(status_code=400, detail="OSS object not found. Please retry upload.")
        if msg == "source_script_required":
            raise HTTPException(status_code=422, detail="SOURCE_SCRIPT_REQUIRED")
        if msg == "source_script_not_found":
            raise HTTPException(status_code=409, detail="SOURCE_SCRIPT_NOT_FOUND")
        if msg == "source_script_invalid":
            raise HTTPException(status_code=409, detail="SOURCE_SCRIPT_INVALID")
        if msg == "upload_file_too_large":
            raise HTTPException(status_code=413, detail="文件超过单文件 500 MiB 上限。")
        raise HTTPException(status_code=500, detail="Internal server error")

    response = contract_ok(UploadTaskConfirmResponse(
        detail=detail, resource_type=existing.resource_type, resource_id=resource_id,
    ).model_dump())
    store_safe_response(request, status_code=200, response=response)
    await db.commit()

    # The completed resource and its replay receipt are durable before post-processing.
    task_result = await db.execute(select(UploadTask).where(UploadTask.id == task_id))
    task = task_result.scalar_one_or_none()
    if task and task.resource_type == "media" and resource_id:
        from models.media_file import MediaFile as MF
        mf_result = await db.execute(select(MF).where(MF.id == resource_id))
        mf = mf_result.scalar_one_or_none()
        if mf:
            await svc.run_upload_post_process(db, mf, task)

    return response


@router.post("/{task_id}/policy", response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))])
async def renew_upload_policy(request: Request, workspace_id: uuid.UUID, task_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)]):
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    task = (await db.execute(select(UploadTask).where(
        UploadTask.id == task_id, UploadTask.workspace_id == workspace_id,
        UploadTask.uploaded_by == request.state.actor_id,
    ).with_for_update())).scalar_one_or_none()
    if task is None:
        raise HTTPException(404, "Upload task not found")
    if task.status != "pending":
        raise HTTPException(409, "UPLOAD_TASK_NOT_PENDING")
    policy = get_oss_presign_post(task.storage_key, expire_seconds=settings.MEDIA_UPLOAD_EXPIRE_SECONDS)
    task.expire_at = datetime.now(timezone.utc) + timedelta(seconds=settings.MEDIA_UPLOAD_EXPIRE_SECONDS)
    response = contract_ok(UploadTaskCreateResponse(task_id=task.id, status=task.status,
        storage_key=task.storage_key, expire_at=task.expire_at, **policy).model_dump())
    store_safe_response(request, status_code=200, response=response)
    await db.commit()
    return response
