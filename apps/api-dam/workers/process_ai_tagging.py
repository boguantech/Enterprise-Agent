"""Lease existing UploadTask rows; Content executes the governed vision scene."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import and_, or_, select

from config import settings
from database import async_session_factory
from dependencies.service_auth import authorize_signed_actor
from integrations.ai_vision_client import generate_tags_for_media
from integrations.content_gateway import VisualTagError
from integrations.oss_client import StorageProviderError
from models.media_file import MediaFile
from models.upload_task import UploadTask
from services.upload_task_service import _persist_ai_tags


def _now():
    return datetime.now(timezone.utc)


async def claim_ai_task():
    async with async_session_factory() as db:
        task = (await db.execute(select(UploadTask).where(
            UploadTask.status == "ready", UploadTask.media_file_id.is_not(None),
            or_(UploadTask.ai_tag_status == "pending", and_(UploadTask.ai_tag_status == "running",
                or_(UploadTask.lease_expires_at <= _now(), UploadTask.lease_expires_at.is_(None)))),
        ).order_by(UploadTask.updated_at, UploadTask.id).limit(1).with_for_update(skip_locked=True))).scalar_one_or_none()
        if task is None:
            return None
        task.lease_token = uuid.uuid4()
        task.lease_expires_at = _now() + timedelta(seconds=settings.TASK_LEASE_SECONDS)
        task.ai_tag_status = "running"
        task.ai_tag_attempts += 1
        task.ai_tag_error = ""
        await db.commit()
        return task


async def finish_ai_task(task, *, tags=None, error="", retryable=False) -> bool:
    async with async_session_factory() as db:
        current = (await db.execute(select(UploadTask).where(
            UploadTask.id == task.id, UploadTask.lease_token == task.lease_token,
            UploadTask.lease_expires_at > _now(), UploadTask.ai_tag_status == "running",
        ).with_for_update())).scalar_one_or_none()
        if current is None:
            return False
        if tags is not None:
            await _persist_ai_tags(db, current.media_file_id, tags)
        current.ai_tag_status = "completed" if tags is not None else (
            "pending" if retryable and current.ai_tag_attempts < settings.AI_TAG_MAX_ATTEMPTS else "failed")
        current.ai_tag_error = error
        current.lease_token = None
        current.lease_expires_at = None
        await db.commit()
        return True


async def process_pending_ai_tags_once(*, limit: int = 5) -> dict[str, int]:
    claimed = completed = failed = 0
    for _ in range(limit):
        task = await claim_ai_task()
        if task is None:
            break
        claimed += 1
        try:
            if task.ai_tag_attempts > settings.AI_TAG_MAX_ATTEMPTS:
                raise VisualTagError("AI_TAG_ATTEMPTS_EXHAUSTED", retryable=False)
            async with async_session_factory() as db:
                await authorize_signed_actor(db, workspace_id=task.workspace_id,
                                             actor_id=task.uploaded_by, min_role="dam_editor")
                media = await db.get(MediaFile, task.media_file_id)
                if media is None or media.availability != "available":
                    raise VisualTagError("MEDIA_UNAVAILABLE", retryable=False)
                storage_key, file_type = media.storage_key, media.file_type
            tags = await generate_tags_for_media(storage_key, file_type, workspace_id=task.workspace_id,
                                                 actor_id=task.uploaded_by, upload_task_id=task.id)
            if await finish_ai_task(task, tags=tags):
                completed += 1
        except Exception as exc:
            code = str(exc) if isinstance(exc, VisualTagError) else "AI_TAG_EXECUTION_FAILED"
            retryable = isinstance(exc, StorageProviderError) or (isinstance(exc, VisualTagError) and exc.retryable)
            await finish_ai_task(task, error=code, retryable=retryable)
            failed += 1
    return {"claimed": claimed, "completed": completed, "failed": failed}
