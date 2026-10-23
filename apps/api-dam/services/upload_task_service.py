"""
上传任务核心业务逻辑。
直接移植自旧项目 files/views.py 中的纯函数和 UploadTask* Views，
重写为 async FastAPI service。

关键规则（必须保留）:
1. create: 先用占位 key 创建任务，拿到 task.id 后再更新成包含 id 的最终 key
2. finalize: UploadTask + MediaFile 必须在同一事务内落库
3. pending → ready 只允许发生一次，select_for_update 保证幂等
4. 后处理（打标/通知）在事务提交后异步触发，失败不回滚主流程
"""
import asyncio
import logging
import os
import uuid
import shutil
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
import hashlib
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from integrations.oss_client import get_oss_presign_post, head_object, open_file_stream, put_object_bytes
from integrations.content_gateway import ContentGatewayError, content_gateway
from models.media_file import MediaFile
from models.finished_video import FinishedVideo
from models.upload_task import UploadTask
from models.user import User, Workspace
from schemas.upload_task import UploadTaskCreateRequest

logger = logging.getLogger(__name__)


# ── 路径工具（移植自旧 files/views.py）───────────────────────────────────────

def _determine_file_type(filename: str, mime_type: str) -> str:
    """根据文件扩展名推断 file_type。"""
    _, ext = os.path.splitext(filename)
    ext = ext.lower().lstrip(".")
    if ext in {"mp4", "mov", "avi", "mkv", "webm"}:
        return "video"
    if ext in {"jpg", "jpeg", "png", "gif", "webp", "bmp"}:
        return "image"
    if ext in {"zip", "rar", "7z", "tar", "gz"}:
        return "package"
    if ext in {"pdf", "doc", "docx", "xls", "xlsx"}:
        return "document"
    return "other"


def _build_storage_key(
    resource_type: str,
    workspace_name: str,
    workspace_id: uuid.UUID,
    user_name: str,
    user_id: uuid.UUID,
    filename: str
) -> str:
    """
    构建 OSS 存储路径。

    格式:
    - media: {ws_name}-{ws_id}/media/{user_name}-{user_id}/{random_hex}.{ext}
    - script: {ws_name}-{ws_id}/scripts/{user_name}-{user_id}/{random_hex}.{ext}
    - scheme: {ws_name}-{ws_id}/schemes/{user_name}-{user_id}/{random_hex}.{ext}
    """
    _, ext = os.path.splitext(filename)
    random_name = f"{uuid.uuid4().hex}{ext.lower()}"

    if resource_type == "script":
        prefix = f"{workspace_name}-{workspace_id}/scripts/{user_name}-{user_id}"
    elif resource_type == "scheme":
        prefix = f"{workspace_name}-{workspace_id}/schemes/{user_name}-{user_id}"
    else:  # media (default)
        prefix = f"{workspace_name}-{workspace_id}/media/{user_name}-{user_id}"

    return f"{prefix}/{random_name}"


def _rename_relative_path_root(relative_path: str, old_name: str, new_name: str) -> str:
    """重命名文件夹时更新 relative_path 中的根目录名。"""
    if not relative_path or not old_name or not new_name:
        return relative_path
    if relative_path == old_name:
        return new_name
    prefix = f"{old_name}/"
    if relative_path.startswith(prefix):
        return f"{new_name}/{relative_path[len(prefix):]}"
    return relative_path


# ── 核心 service 方法 ─────────────────────────────────────────────────────────

async def create_upload_task(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    data: UploadTaskCreateRequest,
) -> tuple[UploadTask, dict]:
    """
    Step 1: 创建上传任务，返回 (task, oss_policy)。
    旧: UploadTaskCreateView.post()

    流程:
    1. 用占位 key 创建 UploadTask(status=pending)
    2. 拿到 task.id 后生成最终 storage_key
    3. 更新 task.storage_key
    4. 生成 OSS 直传策略
    """
    expire_seconds = settings.MEDIA_UPLOAD_EXPIRE_SECONDS
    expire_at = datetime.now(timezone.utc) + timedelta(seconds=expire_seconds)

    task = UploadTask(
        workspace_id=workspace_id,
        uploaded_by=user_id,
        status="pending",
        storage_key="__placeholder__",
        original_filename=data.filename,
        content_type=data.content_type,
        expected_size=data.file_size,
        resource_type=data.resource_type or "media",  # 默认为素材
        review_task_id=data.review_task_id,
        title=data.title or os.path.splitext(data.filename)[0],
        note=data.note,
        folder_name=data.folder_name,
        relative_path=data.relative_path,
        city=data.city,
        script_ids_cache=[str(sid) for sid in data.script_ids],
        tag_option_ids_cache=[str(tid) for tid in data.tag_option_ids],
        expire_at=expire_at,
    )
    db.add(task)
    await db.flush()  # 获取 task.id，不提交事务

    # 查询 workspace 名称和用户 display_name，生成最终 storage_key
    ws_result = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
    workspace = ws_result.scalar_one_or_none()
    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()

    workspace_name = (workspace.name if workspace else str(workspace_id))
    user_name = (user.display_name or user.email.split("@")[0] if user else str(user_id))

    storage_key = _build_storage_key(
        task.resource_type, workspace_name, workspace_id, user_name, user_id, data.filename
    )
    task.storage_key = storage_key
    await db.commit()
    await db.refresh(task)

    policy = get_oss_presign_post(storage_key, expire_seconds=expire_seconds)
    return task, policy


async def get_upload_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
    *,
    workspace_id: uuid.UUID | None = None,
) -> UploadTask | None:
    """
    Step 3 (前端轮询): 查询上传任务状态。
    旧: UploadTaskDetailView.get()

    只允许查询自己的任务（非 admin）。
    """
    conditions = [UploadTask.id == task_id]
    if workspace_id is not None:
        conditions.append(UploadTask.workspace_id == workspace_id)
    if user_id is not None:
        conditions.append(UploadTask.uploaded_by == user_id)
    result = await db.execute(select(UploadTask).where(*conditions))
    return result.scalar_one_or_none()


async def confirm_upload_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
    *,
    workspace_id: uuid.UUID | None = None,
) -> tuple[str, uuid.UUID | None]:
    """
    Step 4 (前端主动 confirm): 验证 OSS 对象存在后落库。
    旧: UploadTaskConfirmView.post()

    返回 (detail, media_file_id)
    - 已 ready: 直接返回 'ok' 和已有 media_file_id
    - pending + OSS 存在: 落库，返回新 media_file_id
    - pending + OSS 不存在: 标记 failed，抛出异常

    select_for_update 保证幂等，防止确认请求并发导致重复落库。
    """
    async with db.begin_nested():
        conditions = [UploadTask.id == task_id]
        if workspace_id is not None:
            conditions.append(UploadTask.workspace_id == workspace_id)
        if user_id is not None:
            conditions.append(UploadTask.uploaded_by == user_id)
        result = await db.execute(select(UploadTask).where(*conditions).with_for_update())
        task = result.scalar_one_or_none()
        if task is None:
            raise ValueError("task_not_found")

        if task.status == "ready":
            return "ok", task.media_file_id

        if task.status != "pending":
            raise ValueError(f"task_status_conflict:{task.status}")

        meta = head_object(task.storage_key)
        if meta is None:
            task.status = "failed"
            task.error_message = "OSS 对象不存在，确认失败"
            await db.flush()
            raise ValueError("oss_object_missing")

        media_file = await _finalize_upload_task(
            db, task, meta=meta, completion_note="前端主动确认"
        )

    await db.commit()  # 提交事务

    # 返回对应的资源 ID
    if task.resource_type == "script":
        return "ok", task.script_id
    elif task.resource_type == "scheme":
        return "ok", task.review_task_id
    elif task.resource_type == "finished_video":
        video_result = await db.execute(
            select(FinishedVideo.id).where(
                FinishedVideo.workspace_id == task.workspace_id,
                FinishedVideo.storage_key == task.storage_key,
            )
        )
        return "ok", video_result.scalar_one_or_none()
    else:
        return "ok", media_file.id if media_file else None


async def _finalize_upload_task(
    db: AsyncSession,
    task: UploadTask,
    *,
    meta: dict,
    etag: str = "",
    completion_note: str = "",
) -> MediaFile | None:
    """
    在当前事务内完成 UploadTask → MediaFile/Script/ReviewTask/FinishedVideo 落库。
    根据 resource_type 分流到不同表。

    必须在 select_for_update 事务块内调用。
    返回 MediaFile（若是 media）或 None（若是 script/scheme/finished_video）。
    """
    from models.script import Script
    from models.review_task import ReviewTask
    from models.finished_video import FinishedVideo

    storage_key = task.storage_key
    actual_size = meta["content_length"]
    mime_type = meta.get("content_type", "") or task.content_type

    # 根据 resource_type 分流
    if task.resource_type == "script":
        # 创建脚本记录
        script = Script(
            workspace_id=task.workspace_id,
            title=task.title or os.path.splitext(task.original_filename)[0],
            content="",  # 纯附件脚本，content 为空
            storage_key=storage_key,
            original_filename=task.original_filename,
            file_size=actual_size,
            status="pending_review",
            source="dam_local",
            created_by=task.uploaded_by,
        )
        db.add(script)
        await db.flush()

        from models.review_task import ReviewTask
        review_task = ReviewTask(
            workspace_id=task.workspace_id,
            target_type="script",
            target_id=script.id,
            source_domain="dam",
            display_title=script.title,
            display_summary=task.note or script.original_filename or "",
            status="pending_review",
            created_by=task.uploaded_by,
        )
        db.add(review_task)
        await db.flush()

        # 更新 UploadTask
        task.status = "ready"
        task.script_id = script.id
        task.review_task_id = review_task.id
        task.actual_size = actual_size
        task.etag = etag or meta.get("etag", "")
        if not task.content_type:
            task.content_type = mime_type
        if completion_note:
            task.error_message = completion_note

        await db.flush()
        return None  # 脚本不返回 MediaFile

    elif task.resource_type == "finished_video":
        source_ids = [uuid.UUID(value) for value in (task.script_ids_cache or [])]
        if len(source_ids) != 1:
            raise ValueError("source_script_required")
        source_script_id = source_ids[0]
        local_script = (
            await db.execute(
                select(Script).where(
                    Script.id == source_script_id,
                    Script.workspace_id == task.workspace_id,
                )
            )
        ).scalar_one_or_none()
        if local_script is not None:
            if local_script.status != "approved":
                raise ValueError("source_script_invalid")
            source_domain = "dam"
            source_hash = hashlib.sha256(
                __import__("rfc8785").dumps({"title": local_script.title, "content": local_script.content})
            ).hexdigest()
        else:
            try:
                source = await content_gateway.get_script_detail(task.workspace_id, source_script_id)
            except ContentGatewayError as exc:
                raise ValueError("source_script_invalid") from exc
            if not source:
                raise ValueError("source_script_not_found")
            source_workspace = str(getattr(source, "workspace_id", None) or (source.get("workspace_id") if isinstance(source, dict) else task.workspace_id))
            source_type = str(getattr(source, "content_type", None) or (source.get("content_type") if isinstance(source, dict) else ""))
            source_status = str(getattr(source, "approval_status", None) or (source.get("approval_status") if isinstance(source, dict) else ""))
            source_hash = str(getattr(source, "snapshot_hash", None) or (source.get("snapshot_hash") if isinstance(source, dict) else ""))
            if source_workspace != str(task.workspace_id) or source_type != "script" or source_status != "confirmed" or len(source_hash) != 64:
                raise ValueError("source_script_invalid")
            source_domain = "content"
        checksum = str(meta.get("checksum") or "")
        if not checksum:
            observed_etag = etag or meta.get("etag", "")
            checksum = f"etag:{observed_etag}" if observed_etag else ""
        finished_video = FinishedVideo(
            workspace_id=task.workspace_id,
            title=task.title or os.path.splitext(task.original_filename)[0],
            description="",
            storage_key=storage_key,
            original_filename=task.original_filename,
            mime_type=mime_type,
            file_size=actual_size,
            script_id=source_script_id,
            uploaded_by=task.uploaded_by,
            review_status="pending_review",
            reject_reason="",
            review_comment="",
            reviewed_by=None,
            reviewed_at=None,
            source_domain=source_domain,
            source_script_submission_id=source_script_id,
            source_script_snapshot_hash=source_hash,
            checksum=checksum,
            etag=etag or meta.get("etag", ""),
            resource_version=1,
            availability="available",
        )
        db.add(finished_video)
        await db.flush()

        review_task = ReviewTask(
            workspace_id=task.workspace_id,
            target_type="finished_video",
            target_id=finished_video.id,
            source_submission_id=source_script_id,
            snapshot_hash=source_hash,
            source_domain=source_domain,
            display_title=finished_video.title,
            display_summary=task.note or task.original_filename or "",
            status="pending_review",
            created_by=task.uploaded_by,
        )
        db.add(review_task)
        await db.flush()

        task.status = "ready"
        finished_video.review_task_id = review_task.id
        task.review_task_id = review_task.id
        task.actual_size = actual_size
        task.etag = etag or meta.get("etag", "")
        if not task.content_type:
            task.content_type = mime_type
        if completion_note:
            task.error_message = completion_note

        await db.flush()
        return None  # 成片不返回 MediaFile

    else:  # media (default)
        media_file = MediaFile(
            workspace_id=task.workspace_id,
            title=task.title or os.path.splitext(os.path.basename(storage_key))[0],
            original_filename=task.original_filename,
            storage_key=storage_key,
            file_type=_determine_file_type(task.original_filename, mime_type),
            mime_type=mime_type,
            file_size=actual_size,
            checksum=str(meta.get("checksum") or (f"etag:{meta['etag']}" if meta.get("etag") else "")),
            etag=etag or meta.get("etag", ""),
            note=task.note,
            folder_name=task.folder_name,
            relative_path=task.relative_path,
            uploaded_by=task.uploaded_by,
            upload_task_id=task.id,
            custom_tags=[],
        )
        try:
            media_file.thumbnail_key = await _store_thumbnail(task)
        except Exception:
            logger.exception("thumbnail_generation_failed upload_task_id=%s", task.id)
        db.add(media_file)
        await db.flush()

        # 更新 UploadTask 状态
        task.status = "ready"
        task.media_file_id = media_file.id
        task.actual_size = actual_size
        task.etag = etag or meta.get("etag", "")
        if not task.content_type:
            task.content_type = mime_type
        if completion_note:
            task.error_message = completion_note

        await db.flush()
        return media_file


def _read_object_bytes(storage_key: str) -> bytes:
    stream = open_file_stream(storage_key)
    return stream.read()


def _jpeg_thumbnail(content: bytes) -> bytes:
    from PIL import Image
    image = Image.open(BytesIO(content))
    image.thumbnail((480, 270))
    output = BytesIO()
    image.convert("RGB").save(output, format="JPEG", quality=80)
    return output.getvalue()


def _video_thumbnail(storage_key: str) -> bytes:
    """Grab a cover frame from a video already stored in the object store."""
    directory = Path(tempfile.mkdtemp())
    source = directory / "source"
    source.write_bytes(_read_object_bytes(storage_key))
    target = source.with_suffix(".jpg")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "1", "-i", str(source), "-frames:v", "1", "-vf", "scale=480:-1", str(target)],
            check=True,
            capture_output=True,
        )
        return target.read_bytes()
    finally:
        shutil.rmtree(directory, ignore_errors=True)


async def _store_thumbnail(task: UploadTask) -> str:
    file_type = _determine_file_type(task.original_filename, task.content_type)
    if file_type == "image":
        content = await asyncio.to_thread(
            lambda: _jpeg_thumbnail(_read_object_bytes(task.storage_key))
        )
    elif file_type == "video":
        content = await asyncio.to_thread(_video_thumbnail, task.storage_key)
    else:
        return ""
    key = f"{task.storage_key}.thumb.jpg"
    await asyncio.to_thread(put_object_bytes, key, content, "image/jpeg")
    return key


async def run_upload_post_process(
    db: AsyncSession,
    media_file: MediaFile | None,
    task: UploadTask,
) -> None:
    """
    事务提交后的异步后处理：标签继承、城市标签、通知。
    旧: _run_upload_post_process()

    失败不影响主流程（media_file 已 ready）。
    仅对 media 类型执行，script/scheme 不需要打标。
    """
    if media_file is None or task.resource_type != "media":
        return

    try:
        if not media_file.thumbnail_key:
            media_file.thumbnail_key = await _store_thumbnail(task)
            await db.flush()
    except Exception as e:
        logger.exception("thumbnail_generation_failed media_file_id=%s", media_file.id)

    try:
        await _apply_tags(db, media_file, task)
    except Exception as e:
        logger.exception(
            "post_process apply_tags failed media_file_id=%s error_type=%s",
            media_file.id,
            type(e).__name__,
        )

    # AI 打标由现有 DAM worker 异步领取；状态写回与上传事实分离，
    # 但仍在同一确认请求的数据库 session 中持久化任务状态。
    task.ai_tag_status = "pending"
    task.ai_tag_error = ""
    await db.commit()


async def _apply_tags(db: AsyncSession, media_file: MediaFile, task: UploadTask) -> None:
    """
    标签继承逻辑。
    旧: _apply_tags(media_file, script_ids, preset_option_ids)

    1. 写入用户预选的结构化标签选项
    2. 继承关联脚本的 confirmed_tags（通过 Content API 或软引用获取）
    3. 城市标签快捷值
    """
    from models.media_file import MediaTag, TagDimension, TagOption

    tag_ids = [uuid.UUID(tid) for tid in (task.tag_option_ids_cache or [])]

    # 写入预选标签
    for tag_option_id in tag_ids:
        tag = MediaTag(
            workspace_id=media_file.workspace_id,
            media_file_id=media_file.id,
            tag_option_id=tag_option_id,
            source="manual",
        )
        db.add(tag)

    # 城市标签
    if task.city:
        city_option = await _get_or_create_city_option(db, media_file.workspace_id, task.city)
        if city_option:
            tag = MediaTag(
                workspace_id=media_file.workspace_id,
                media_file_id=media_file.id,
                tag_option_id=city_option.id,
                source="manual",
            )
            db.add(tag)

    await db.flush()

    if task.script_ids_cache:
        from services.media_service import update_media_scripts
        try:
            await update_media_scripts(
                db,
                media_file,
                [uuid.UUID(value) for value in task.script_ids_cache],
                actor_id=task.uploaded_by,
            )
        except ValueError as exc:
            # Upload remains ready; an unchecked cross-domain relation must
            # never be persisted. The caller can retry linking explicitly.
            logger.warning(
                "script relation skipped media_file_id=%s reason=%s", media_file.id, exc
            )


async def _get_or_create_city_option(
    db: AsyncSession, workspace_id: uuid.UUID, city_name: str
) -> "TagOption | None":
    """
    在该 workspace 的地域维度下 get_or_create 城市 TagOption。
    旧: _get_or_create_city_option(project, city_name)
    """
    from models.media_file import TagDimension, TagOption

    result = await db.execute(
        select(TagDimension).where(
            TagDimension.name == "地域维度",
            TagDimension.workspace_id == workspace_id,
        )
    )
    dim = result.scalar_one_or_none()
    if not dim:
        dim = TagDimension(
            workspace_id=workspace_id,
            name="地域维度",
            is_system=False,
            order=1,
        )
        db.add(dim)
        await db.flush()

    result = await db.execute(
        select(TagOption).where(
            TagOption.dimension_id == dim.id,
            TagOption.value == city_name,
        )
    )
    option = result.scalar_one_or_none()
    if not option:
        option = TagOption(dimension_id=dim.id, value=city_name, order=0)
        db.add(option)
        await db.flush()

    return option


async def _persist_ai_tags(session: AsyncSession, media_file_id: uuid.UUID, tags: list[str]) -> None:
    """Replace the visual tag set in the caller's lease-checked transaction."""
    from models.media_file import MediaFile, MediaTag
    from sqlalchemy import delete

    media = await session.get(MediaFile, media_file_id)
    if media is None or media.availability != "available":
        raise ValueError("MEDIA_UNAVAILABLE")
    clean = list(dict.fromkeys(tag.strip() for tag in tags if tag.strip()))[:10]
    await session.execute(delete(MediaTag).where(MediaTag.media_file_id == media_file_id,
                                                MediaTag.source == "vision_llm"))
    session.add_all([MediaTag(workspace_id=media.workspace_id, media_file_id=media_file_id,
                             tag_text=tag, source="vision_llm") for tag in clean])
