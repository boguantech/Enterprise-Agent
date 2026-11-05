"""
文件夹下载路由。
旧: files/views.py FolderDownloadLinkView / FolderDownloadView / FolderDownloadTaskDetailView
新: /api/v1/dam/{workspace_id}/media/folders/*
"""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from dependencies.service_auth import require_content_hmac_actor
from integrations.oss_client import get_download_url
from models.media_file import MediaFile
from models.upload_task import FolderDownloadTask
from integrations.contract import contract_ok, contract_page
from schemas.media import FolderDownloadLinkResponse, FolderDownloadTaskResponse, FolderSummaryResponse
from schemas.upload_task import normalize_folder_name, normalize_relative_upload_path

router = APIRouter(prefix="/media/folders", tags=["folders"])


@router.get("", response_model=dict, dependencies=[Depends(require_content_hmac_actor("dam_downloader"))])
async def list_folders(
    workspace_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    prefix: str | None = Query(None, max_length=255),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    """返回真实素材文件夹摘要，按 Workspace 隔离并支持稳定分页。"""
    result = await db.execute(
        select(MediaFile.folder_name, MediaFile.relative_path, MediaFile.file_size).where(
            MediaFile.workspace_id == workspace_id,
            MediaFile.folder_name != "",
            MediaFile.storage_key != "",
            MediaFile.availability != "deleted",
        )
    )
    summaries: dict[str, list[int]] = {}
    for folder_name, relative_path, file_size in result.all():
        for path in _folder_prefixes(folder_name, relative_path):
            if prefix and path != prefix and not path.startswith(prefix.rstrip("/") + "/"):
                continue
            bucket = summaries.setdefault(path, [0, 0])
            bucket[0] += 1
            bucket[1] += int(file_size or 0)
    names = sorted(summaries)
    total = len(names)
    start = (page - 1) * page_size
    data = [
        FolderSummaryResponse(name=name, total_files=summaries[name][0], total_size=summaries[name][1]).model_dump()
        for name in names[start : start + page_size]
    ]
    return contract_page(data, total, page, page_size)


def _folder_prefixes(folder_name: str, relative_path: str) -> list[str]:
    """Return every real directory containing a media file."""
    root = normalize_folder_name(folder_name)
    if not root:
        return []
    relative = normalize_relative_upload_path(relative_path)
    relative_dir = relative.rsplit("/", 1)[0] if "/" in relative else ""
    combined = "/".join(part for part in (root, relative_dir) if part)
    segments = combined.split("/")
    return ["/".join(segments[:depth]) for depth in range(1, len(segments) + 1)]


def _folder_media_conditions(folder_name: str):
    """Match files stored directly in or below a folder prefix."""
    folder_name = normalize_folder_name(folder_name)
    if not folder_name:
        return MediaFile.folder_name == ""
    segments = folder_name.split("/")
    if len(segments) == 1:
        return MediaFile.folder_name == folder_name
    conditions = [
        MediaFile.folder_name == folder_name,
        MediaFile.folder_name.like(f"{folder_name}/%"),
    ]
    for depth in range(1, len(segments)):
        ancestor = "/".join(segments[:depth])
        descendant = "/".join(segments[depth:])
        conditions.append(
            and_(
                MediaFile.folder_name == ancestor,
                MediaFile.relative_path.like(f"{descendant}/%"),
            )
        )
    return or_(*conditions)


async def _count_folder_size(
    db: AsyncSession, workspace_id: uuid.UUID, folder_name: str
) -> tuple[int, int]:
    """返回 (total_files, total_size_bytes)。"""
    from sqlalchemy import func
    result = await db.execute(
        select(func.count(), func.sum(MediaFile.file_size)).where(
            MediaFile.workspace_id == workspace_id,
            _folder_media_conditions(folder_name),
            MediaFile.storage_key != "",
            MediaFile.availability != "deleted",
        )
    )
    row = result.one()
    return row[0] or 0, row[1] or 0


def _user_can_access_task(task: FolderDownloadTask, user_id: uuid.UUID, dam_role: str) -> bool:
    if dam_role == "dam_admin":
        return True
    if task.requested_by == user_id:
        return True
    return False


@router.get(
    "/download-link",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_folder_download_link(
    workspace_id: uuid.UUID,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    folder_name: str = Query(...),
    _: str = Depends(require_content_hmac_actor("dam_downloader")),
):
    """
    获取文件夹下载链接。
    旧: GET /api/files/folders/download-link/   FolderDownloadLinkView
    新: GET /api/v1/dam/{workspace_id}/media/folders/download-link

    **任意尺寸**的文件夹都创建异步打包任务并返回 task_id 供前端轮询:
    ``dam-folder-worker`` 领取任务后真实打包 ZIP 并上传对象存储，轮询接口
    在终态返回短期 URL。这里刻意不做尺寸阈值分流——同步打包会让大文件夹
    长期占用 HTTP 请求，小文件夹走同步分支则要求一个并不存在的同步打包器
    （旧实现正是对它们返回 503 FOLDER_DOWNLOAD_PROVIDER_UNAVAILABLE）。
    """
    try:
        folder_name = normalize_folder_name(folder_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not folder_name:
        raise HTTPException(status_code=400, detail="folder_name is required")

    if settings.STORAGE_BACKEND.strip().lower() not in {"s3", "oss"}:
        raise HTTPException(status_code=503, detail="STORAGE_PROVIDER_UNAVAILABLE")

    total_files, total_size = await _count_folder_size(db, workspace_id, folder_name)
    if total_files == 0:
        raise HTTPException(status_code=404, detail="Folder not found or has no downloadable files")

    filename = f"{folder_name}.zip"

    task = FolderDownloadTask(
        workspace_id=workspace_id,
        requested_by=request.state.actor_id,
        folder_name=folder_name,
        total_files=total_files,
        total_size=total_size,
        status="pending",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    return contract_ok(
        FolderDownloadLinkResponse(
            mode="async",
            task_id=task.id,
            status="pending",
            filename=filename,
            total_files=total_files,
            total_size=total_size,
        ).model_dump()
    )


@router.get(
    "/download-tasks/{task_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_folder_download_task(
    workspace_id: uuid.UUID,
    task_id: uuid.UUID,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: str = Depends(require_content_hmac_actor("dam_downloader")),
):
    """
    轮询文件夹异步打包任务状态。
    旧: GET /api/files/folders/download-tasks/{pk}/
    新: GET /api/v1/dam/{workspace_id}/media/folders/download-tasks/{id}
    """
    result = await db.execute(
        select(FolderDownloadTask).where(
            FolderDownloadTask.id == task_id,
            FolderDownloadTask.workspace_id == workspace_id,
        )
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Download task not found")

    actor_id = request.state.actor_id
    dam_role = request.state.actor_role
    if not _user_can_access_task(task, actor_id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to access this task")

    # 检查是否已过期
    from datetime import datetime, timezone
    if (
        task.status == "done"
        and task.expires_at
        and task.expires_at <= datetime.now(timezone.utc)
    ):
        task.status = "expired"
        await db.commit()
        await db.refresh(task)

    data = FolderDownloadTaskResponse.model_validate(task).model_dump()

    # 附加下载 URL（已完成且未过期）
    if task.status == "done" and task.zip_storage_key:
        filename = f"{task.folder_name}.zip"
        data["download_url"] = get_download_url(task.zip_storage_key, filename)
        if task.expires_at:
            from datetime import datetime, timezone
            seconds = int((task.expires_at - datetime.now(timezone.utc)).total_seconds())
            data["expires_in"] = max(seconds, 0)
        data["filename"] = filename

    return contract_ok(data)
