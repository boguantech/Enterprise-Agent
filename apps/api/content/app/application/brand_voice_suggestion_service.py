from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.storage import LocalStorageAdapter
from app.exceptions import AppError, ConflictError, NotFoundError
from app.models.task_run import TaskRun


TASK_TYPE = "brandkit.voice.suggest"
TERMINAL_STATUSES = {"completed", "failed", "cancelled"}
SUPPORTED_FILE_SUFFIXES = {".pdf", ".doc", ".docx", ".pptx", ".xlsx", ".csv", ".txt", ".md"}
MAX_SOURCE_BYTES = 300 * 1024 * 1024


def _safe_error(task: TaskRun) -> str | None:
    if task.status != "failed":
        return None
    raw = str(task.error_message or "")
    if "BRAND_VOICE_SUGGESTION_TIMEOUT" in raw:
        return "品牌语气建议生成超时，请稍后重试。"
    if "NO_LLM_CONFIGURED" in raw:
        return "品牌语气建议服务尚未配置。"
    return "品牌语气建议生成失败，请检查文件内容后重试。"


def to_public_response(task: TaskRun) -> dict[str, Any]:
    params = dict(task.params or {})
    return {
        "id": task.id,
        "brandkit_id": task.entity_id,
        "status": task.status,
        "progress": task.progress,
        "suggestion": params.get("suggestion") if task.status == "completed" else None,
        "error_message": _safe_error(task),
        "cancel_requested": bool(params.get("cancel_requested")),
        "created_at": task.created_at,
        "started_at": task.started_at,
        "finished_at": task.finished_at,
    }


async def _delete_source(task: TaskRun, storage: LocalStorageAdapter | None = None) -> None:
    params = dict(task.params or {})
    storage_uri = str(params.get("source_storage_uri") or "").strip()
    if storage_uri:
        await (storage or LocalStorageAdapter()).delete_file(storage_uri)
    params.pop("source_storage_uri", None)
    params.pop("source_url", None)
    params.pop("source_filename", None)
    task.params = params


async def create_job(
    db: AsyncSession,
    *,
    brandkit_id: uuid.UUID,
    file: UploadFile | None,
    url: str | None,
) -> TaskRun:
    from app.application.task_service import enqueue_task

    source_params: dict[str, Any]
    storage = LocalStorageAdapter()
    normalized_url = str(url or "").strip()
    if file and file.filename:
        suffix = Path(file.filename).suffix.lower()
        if suffix not in SUPPORTED_FILE_SUFFIXES:
            raise AppError(
                "UNSUPPORTED_BRAND_SOURCE",
                "不支持该文件格式。请上传 PDF、DOCX、PPTX、XLSX、CSV 或 TXT。",
                400,
            )
        declared_size = getattr(file, "size", None)
        if isinstance(declared_size, int) and declared_size > MAX_SOURCE_BYTES:
            raise AppError("BRAND_SOURCE_TOO_LARGE", "文件大小超过 300 MB 限制。", 413)
        raw = await file.read()
        if len(raw) > MAX_SOURCE_BYTES:
            raise AppError("BRAND_SOURCE_TOO_LARGE", "文件大小超过 300 MB 限制。", 413)
        if not raw:
            raise AppError("EMPTY_BRAND_SOURCE", "文件内容为空。", 400)
        source_uri = await storage.save_file(
            raw,
            f"source{suffix}",
            sub_path=f"tmp/brand_voice/{brandkit_id}",
        )
        source_params = {
            "source_kind": "file",
            "source_storage_uri": source_uri,
            "source_filename": f"brand-source{suffix}",
        }
    elif normalized_url:
        source_params = {"source_kind": "url", "source_url": normalized_url}
    else:
        raise AppError("BRAND_SOURCE_REQUIRED", "请上传品牌文件或填写品牌介绍链接。", 400)

    task = await enqueue_task(
        db,
        task_type=TASK_TYPE,
        entity_type="brandkit",
        entity_id=brandkit_id,
        params=source_params,
        max_attempts=1,
    )
    await db.commit()
    await db.refresh(task)
    return task


async def get_job(
    db: AsyncSession,
    *,
    brandkit_id: uuid.UUID,
    job_id: uuid.UUID,
) -> TaskRun:
    task = await db.get(TaskRun, job_id)
    if task is None or task.task_type != TASK_TYPE or task.entity_id != brandkit_id:
        raise NotFoundError("BrandVoiceSuggestionJob", str(job_id))
    return task


async def cancel_job(db: AsyncSession, task: TaskRun) -> TaskRun:
    if task.status in TERMINAL_STATUSES:
        return task
    params = dict(task.params or {})
    params["cancel_requested"] = True
    task.params = params
    if task.status == "pending":
        task.status = "cancelled"
        task.finished_at = datetime.now(timezone.utc)
        await _delete_source(task)
    await db.commit()
    await db.refresh(task)
    return task


async def delete_job(db: AsyncSession, task: TaskRun) -> None:
    if task.status not in TERMINAL_STATUSES:
        raise ConflictError("Brand voice suggestion job must be terminal before deletion")
    await _delete_source(task)
    await db.delete(task)
    await db.commit()


async def delete_jobs_for_brandkit(db: AsyncSession, brandkit_id: uuid.UUID) -> None:
    tasks = list(
        (
            await db.execute(
                select(TaskRun).where(
                    TaskRun.task_type == TASK_TYPE,
                    TaskRun.entity_id == brandkit_id,
                )
            )
        )
        .scalars()
        .all()
    )
    for task in tasks:
        await _delete_source(task)
    await db.execute(
        delete(TaskRun).where(
            TaskRun.task_type == TASK_TYPE,
            TaskRun.entity_id == brandkit_id,
        )
    )


async def execute_job(db: AsyncSession, task: TaskRun) -> None:
    from app.adapters.ai import get_ai_adapter
    from app.api.ai import extract_text_from_source
    from app.api.brandkits import _suggest_brand_voice_bounded

    params = dict(task.params or {})
    if params.get("cancel_requested"):
        task.status = "cancelled"
        await _delete_source(task)
        return

    storage = LocalStorageAdapter()
    upload: UploadFile | None = None
    url: str | None = None
    if params.get("source_kind") == "file":
        raw = await storage.get_file(str(params.get("source_storage_uri") or ""))
        upload = UploadFile(
            filename=str(params.get("source_filename") or "brand-source.txt"),
            file=io.BytesIO(raw),
        )
    else:
        url = str(params.get("source_url") or "")

    try:
        text, _, _ = await extract_text_from_source(
            file=upload,
            url=url,
            context_label=f"brand-voice-job={task.id}",
        )
        adapter = await get_ai_adapter(db, scene_key="brandkit_extract", model_type="text_llm")
        suggestion = await _suggest_brand_voice_bounded(adapter, text)
        await db.refresh(task)
        params = dict(task.params or {})
        if params.get("cancel_requested") or task.status == "cancelled":
            task.status = "cancelled"
            params.pop("suggestion", None)
        else:
            params["suggestion"] = suggestion
        task.params = params
    finally:
        await _delete_source(task, storage)
