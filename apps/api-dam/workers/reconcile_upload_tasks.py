"""
补偿任务：扫描长期 pending 的 UploadTask，和 OSS 对账并修正状态。
直接移植自旧项目 files/management/commands/reconcile_upload_tasks.py

用法:
  python workers/reconcile_upload_tasks.py
  python workers/reconcile_upload_tasks.py --timeout-minutes 30 --dry-run
"""
import argparse
import asyncio
import logging
import sys
from datetime import datetime, timezone, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, ".")

from database import async_session_factory
from integrations.oss_client import head_object
from integrations.contract import redact_log_value
from models.upload_task import UploadTask
from models.media_file import MediaFile

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


async def reconcile(timeout_minutes: int = 15, dry_run: bool = False) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
    confirmed = failed = skipped = 0

    async with async_session_factory() as db:
        result = await db.execute(
            select(UploadTask).where(
                UploadTask.status == "pending",
                UploadTask.created_at < cutoff,
            )
        )
        stale_tasks = result.scalars().all()
        total = len(stale_tasks)
        logger.info("Found %d stale pending tasks (timeout: %d min)", total, timeout_minutes)

        if dry_run:
            logger.info("[dry-run] No DB changes will be made")

        for task in stale_tasks:
            logger.info(
                "  Processing task_id=%s object_ref=%s created=%s",
                task.id, redact_log_value(task.storage_key), task.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            )
            meta = head_object(task.storage_key)

            if meta is None:
                logger.warning("    → OSS object missing, marking failed")
                if not dry_run:
                    task.status = "failed"
                    task.error_message = f"reconcile: OSS object missing after {timeout_minutes}min"
                    await db.flush()
                failed += 1
            else:
                logger.info("    → OSS object exists (%d bytes), attempting confirm", meta["content_length"])
                if dry_run:
                    confirmed += 1
                    continue

                try:
                    # Import service inline to avoid circular imports at module level
                    from services.upload_task_service import _finalize_upload_task, run_upload_post_process
                    async with db.begin_nested():
                        # Re-fetch with lock
                        locked = await db.execute(
                            select(UploadTask)
                            .where(UploadTask.id == task.id)
                            .with_for_update()
                        )
                        task_locked = locked.scalar_one_or_none()
                        if task_locked is None or task_locked.status != "pending":
                            logger.info("    → status changed to %s, skipping", task_locked.status if task_locked else "gone")
                            skipped += 1
                            continue

                        media_file = await _finalize_upload_task(
                            db, task_locked, meta=meta, completion_note="reconcile"
                        )

                    await run_upload_post_process(db, media_file, task_locked)
                    await db.commit()
                    confirmed += 1
                    logger.info("    → confirmed, media_file_id=%s", media_file.id)

                except Exception as e:
                    await db.rollback()
                    logger.error(
                        "    → confirm failed, marking orphaned error_type=%s",
                        type(e).__name__,
                    )
                    task.status = "orphaned"
                    task.error_message = "reconcile failed"
                    await db.commit()

        await db.commit()

    suffix = " [dry-run]" if dry_run else ""
    logger.info("Done%s: confirmed=%d failed=%d skipped=%d total=%d", suffix, confirmed, failed, skipped, total)


def main():
    parser = argparse.ArgumentParser(description="Reconcile stale upload tasks with OSS")
    parser.add_argument("--timeout-minutes", type=int, default=15)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    asyncio.run(reconcile(args.timeout_minutes, args.dry_run))


if __name__ == "__main__":
    main()
