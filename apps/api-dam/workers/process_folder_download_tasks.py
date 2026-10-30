"""
文件夹下载任务 worker。
直接移植自旧项目 files/download_tasks.py + process_folder_download_tasks management command。

用法:
  python workers/process_folder_download_tasks.py           # 持续轮询
  python workers/process_folder_download_tasks.py --once    # 处理一轮后退出
"""
import argparse
import asyncio
import logging
import os
import shutil
import sys
import tempfile
import time
import uuid
import zipfile
import json

sys.path.insert(0, ".")

from datetime import datetime, timezone, timedelta
from sqlalchemy import select, and_, or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import async_session_factory
from models.upload_task import FolderDownloadTask
from models.media_file import MediaFile
from integrations.oss_client import open_file_stream, multipart_upload_file, delete_file
from integrations.contract import redact_log_value
from routers.folders import _folder_media_conditions
from workers.readiness import heartbeat

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

CHUNK_SIZE = 64 * 1024


def _build_zip_storage_key(task: FolderDownloadTask) -> str:
    return f"downloads/folder-zips/{task.workspace_id}/{task.requested_by}/{task.id}/{uuid.uuid4().hex}.zip"


def _build_archive_name(media_file: MediaFile, folder_name: str, used_names: set) -> str:
    root = str(media_file.folder_name or "").strip().replace("\\", "/")
    relative_path = str(media_file.relative_path or "").strip().replace("\\", "/")
    full_path = "/".join(part for part in (root, relative_path) if part)
    prefix = f"{folder_name.rstrip('/')}/"
    candidate = full_path[len(prefix):] if full_path.startswith(prefix) else (relative_path or os.path.basename(media_file.storage_key))
    base, ext = os.path.splitext(candidate)
    index = 2
    while candidate in used_names:
        candidate = f"{base}({index}){ext}"
        index += 1
    used_names.add(candidate)
    return candidate


async def claim_pending_task(db: AsyncSession) -> FolderDownloadTask | None:
    now = datetime.now(timezone.utc)
    task = (await db.execute(select(FolderDownloadTask).where(or_(
        FolderDownloadTask.status == "pending",
        and_(FolderDownloadTask.status == "running", or_(FolderDownloadTask.lease_expires_at <= now,
                                                       FolderDownloadTask.lease_expires_at.is_(None))),
    )).order_by(FolderDownloadTask.created_at).limit(1).with_for_update(skip_locked=True))).scalar_one_or_none()
    if task is not None:
        task.status = "running"
        task.started_at = now
        task.lease_token = uuid.uuid4()
        task.lease_expires_at = now + timedelta(seconds=settings.TASK_LEASE_SECONDS)
        task.error_message = ""
    await db.commit()
    return task


def _lease_condition(task):
    return (FolderDownloadTask.id == task.id, FolderDownloadTask.lease_token == task.lease_token,
            FolderDownloadTask.status == "running", FolderDownloadTask.lease_expires_at > datetime.now(timezone.utc))


async def renew_lease(task):
    async with async_session_factory() as db:
        result = await db.execute(update(FolderDownloadTask).where(*_lease_condition(task)).values(
            lease_expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.TASK_LEASE_SECONDS)))
        await db.commit()
        return result.rowcount == 1


async def finish_task(task, *, storage_key="", size=0, error=""):
    async with async_session_factory() as db:
        result = await db.execute(update(FolderDownloadTask).where(*_lease_condition(task)).values(
            status="failed" if error else "done", zip_storage_key=storage_key, zip_size=size,
            error_message=error, finished_at=datetime.now(timezone.utc), lease_token=None, lease_expires_at=None,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.FOLDER_DOWNLOAD_ZIP_EXPIRE_HOURS)))
        await db.commit()
        return result.rowcount == 1


def build_archive(task: FolderDownloadTask, files: list[MediaFile]) -> tuple[str, int]:
    """Blocking storage/zip work; caller holds no database session."""
    if not files:
        raise RuntimeError("FOLDER_EMPTY")
    # 磁盘空间检查
    os.makedirs(settings.ZIP_TEMP_DIR, exist_ok=True)
    required = int(task.total_size * 1.1) + 512 * 1024 * 1024
    free = shutil.disk_usage(settings.ZIP_TEMP_DIR).free
    if free < required:
        raise RuntimeError(f"Insufficient temp space: required {required}, free {free}")

    zip_storage_key = _build_zip_storage_key(task)
    zip_temp_path = ""

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".zip",
            prefix=f"folder-download-{task.id}-",
            dir=settings.ZIP_TEMP_DIR,
            delete=False,
        ) as tmp:
            zip_temp_path = tmp.name

        used_names: set = set()
        with zipfile.ZipFile(zip_temp_path, mode="w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
            for media_file in files:
                archive_name = _build_archive_name(media_file, task.folder_name, used_names)
                source = open_file_stream(media_file.storage_key)
                try:
                    with archive.open(archive_name, "w") as target:
                        while True:
                            chunk = source.read(CHUNK_SIZE)
                            if not chunk:
                                break
                            target.write(chunk)
                finally:
                    source.close()
                logger.info("  zipped object_ref=%s", redact_log_value(media_file.storage_key))

        zip_size = os.path.getsize(zip_temp_path)
        logger.info("folder_download_task=%s zip built size=%d", task.id, zip_size)

        if multipart_upload_file(zip_temp_path, zip_storage_key) is None:
            raise RuntimeError("STORAGE_PROVIDER_UNAVAILABLE")
        logger.info("folder_download_task=%s uploaded object_ref=%s", task.id, redact_log_value(zip_storage_key))

        return zip_storage_key, zip_size

    finally:
        if zip_temp_path and os.path.exists(zip_temp_path):
            os.remove(zip_temp_path)


async def process_task(task: FolderDownloadTask) -> None:
    async with async_session_factory() as db:
        files = list((await db.execute(select(MediaFile).where(
            _folder_media_conditions(task.folder_name), MediaFile.workspace_id == task.workspace_id,
            MediaFile.availability == "available",
        ).order_by(MediaFile.id))).scalars().all())
    work = asyncio.create_task(asyncio.to_thread(build_archive, task, files))
    owned = True
    try:
        while not work.done():
            await asyncio.wait({work}, timeout=max(1, settings.TASK_LEASE_SECONDS / 3))
            if not work.done() and owned:
                owned = await renew_lease(task)
        storage_key, size = await work
        if not owned or not await finish_task(task, storage_key=storage_key, size=size):
            await asyncio.to_thread(delete_file, storage_key)
    except Exception as exc:
        logger.error("folder task failed task_id=%s error_type=%s", task.id, type(exc).__name__)
        await finish_task(task, error="FOLDER_DOWNLOAD_FAILED")


async def run_worker(once: bool = False, sleep_seconds: int = 5) -> None:
    readiness = os.getenv("DAM_FOLDER_WORKER_READINESS_FILE", "/tmp/dam-folder-worker-readiness.json")
    async with heartbeat(readiness, "dam-folder-worker"):
      while True:
        try:
            async with async_session_factory() as db:
                task = await claim_pending_task(db)
            if task is not None:
                await process_task(task)
        except Exception as exc:
            logger.error("folder worker failed error_type=%s", type(exc).__name__)
        if once:
            return
        await asyncio.sleep(sleep_seconds)


def main():
    parser = argparse.ArgumentParser(description="Process folder download tasks")
    parser.add_argument("--once", action="store_true", help="Process one batch then exit")
    parser.add_argument("--sleep-seconds", type=int, default=5)
    args = parser.parse_args()
    asyncio.run(run_worker(once=args.once, sleep_seconds=args.sleep_seconds))


if __name__ == "__main__":
    main()
