from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from sqlalchemy import delete, or_, select

from app.database import async_session_factory
from app.models.publishing_channel import PublishingChannel
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun


def _task_matches(task: TaskRun, job_ids: set[str]) -> bool:
    if task.entity_type == "publish_job" and str(task.entity_id) in job_ids:
        return True
    params = task.params if isinstance(task.params, dict) else {}
    return str(params.get("publishing_job_id") or params.get("job_id") or "") in job_ids


async def run(*, execute: bool) -> dict[str, Any]:
    async with async_session_factory() as session:
        channels = list(
            (
                await session.execute(
                    select(PublishingChannel).where(
                        PublishingChannel.adapter_type == "internal_self_review"
                    )
                )
            ).scalars().all()
        )
        channel_ids = {channel.id for channel in channels}
        jobs = []
        if channel_ids:
            jobs = list(
                (
                    await session.execute(
                        select(PublishingJob).where(
                            or_(
                                PublishingJob.review_channel_id.in_(channel_ids),
                                PublishingJob.channel_id.in_(channel_ids),
                            )
                        )
                    )
                ).scalars().all()
            )
        job_ids = {str(job.id) for job in jobs}
        tasks = list((await session.execute(select(TaskRun))).scalars().all())
        related_tasks = [task for task in tasks if _task_matches(task, job_ids)]

        result = {
            "internal_self_review_channel_count": len(channels),
            "associated_publishing_job_count": len(jobs),
            "associated_task_run_count": len(related_tasks),
            "channel_ids": sorted(str(channel.id) for channel in channels),
            "publishing_job_ids": sorted(job_ids),
            "execute": execute,
        }
        if execute:
            if related_tasks:
                await session.execute(
                    delete(TaskRun).where(TaskRun.id.in_([task.id for task in related_tasks]))
                )
            if jobs:
                await session.execute(
                    delete(PublishingJob).where(PublishingJob.id.in_([job.id for job in jobs]))
                )
            if channels:
                await session.execute(
                    delete(PublishingChannel).where(
                        PublishingChannel.id.in_([channel.id for channel in channels])
                    )
                )
            await session.commit()
        return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preview or remove legacy internal Content self-review data."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Commit the cleanup; without it the command is preview-only.",
    )
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(execute=args.execute)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
