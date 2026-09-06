"""Create and exactly clean one Content-only manual-metrics acceptance fixture.

This script never creates a platform account, executor task, remote ID, or
platform evidence.  It intentionally refuses cleanup if any TaskRun references
the fixture so an unexpected side effect cannot be hidden.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select

from app.database import async_session_factory
from app.models.creation import Creation
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.models.user import User


CREATION_ID = uuid.UUID("c17ce000-0717-4c00-8000-000000000002")
JOB_ID = uuid.UUID("d17ce000-0717-4d00-8000-000000000002")
DEFAULT_EMAIL = "acceptance-admin@example.com"


async def _task_run_count(session) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(TaskRun)
            .where(
                or_(
                    TaskRun.entity_id == JOB_ID,
                    TaskRun.params["publishing_job_id"].as_string() == str(JOB_ID),
                )
            )
        )
        or 0
    )


async def _status(session) -> dict[str, object]:
    job = await session.get(PublishingJob, JOB_ID)
    refs = job.remote_refs if job is not None and isinstance(job.remote_refs, dict) else {}
    external = refs.get("external_execution") if isinstance(refs.get("external_execution"), dict) else {}
    actual = refs.get("actual_metrics") if isinstance(refs.get("actual_metrics"), dict) else {}
    manual = actual.get("manual_snapshot") if isinstance(actual.get("manual_snapshot"), dict) else {}
    performance = actual.get("content_performance") if isinstance(actual.get("content_performance"), dict) else {}
    return {
        "creation_id": str(CREATION_ID),
        "publishing_job_id": str(JOB_ID),
        "creation_rows": int(
            await session.scalar(
                select(func.count()).select_from(Creation).where(Creation.id == CREATION_ID)
            )
            or 0
        ),
        "publishing_job_rows": int(
            await session.scalar(
                select(func.count())
                .select_from(PublishingJob)
                .where(PublishingJob.id == JOB_ID)
            )
            or 0
        ),
        "task_run_rows": await _task_run_count(session),
        "platform_account_id_present": bool(external.get("platform_account_id")),
        "remote_id_present": bool(external.get("remote_id")),
        "manual_snapshot_present": bool(manual),
        "cost": actual.get("cost"),
        "reading_users": performance.get("reading_users"),
        "reading_count": performance.get("reading_count"),
        "source_reference": manual.get("source_reference"),
    }


async def _create(session) -> dict[str, object]:
    current = await _status(session)
    if current["creation_rows"] or current["publishing_job_rows"]:
        raise RuntimeError(f"Disposable fixture IDs already exist: {current}")

    email = os.environ.get("ACCEPTANCE_EMAIL", DEFAULT_EMAIL)
    actor = await session.scalar(select(User).where(User.email == email))
    if actor is None:
        raise RuntimeError(f"Acceptance user not found: {email}")

    now = datetime.now(timezone.utc)
    creation = Creation(
        id=CREATION_ID,
        workspace_id=actor.workspace_id,
        title="Disposable zero-cost metrics acceptance 2026-07-17",
        content=(
            "Content-only disposable fixture. No platform account, executor, "
            "remote ID, or platform send."
        ),
        content_type="article",
        tags=["acceptance-disposable"],
        source_app="manual",
        source_note="Authorized disposable zero-cost report acceptance",
        structured_content={
            "platform": "wechat_gzh",
            "default_platform": "wechat_gzh",
        },
    )
    job = PublishingJob(
        id=JOB_ID,
        workspace_id=actor.workspace_id,
        creation_id=CREATION_ID,
        status="confirmed",
        payload_snapshot={"title": creation.title, "content": creation.content},
        review_status="delivered",
        approval_status="confirmed",
        dispatch_status="not_requested",
        source_platform_id="wechat_gzh",
        review_delivered_at=now,
        confirmed_at=now,
        remote_refs={
            "external_execution": {
                "platform": "wechat_official_account",
                "mode": "draft",
                "status": "user_confirmed_sent",
                "draft_status": "local_draft_saved",
                "confirmation_scope": "same_profile_local",
                "local_draft_id": "acceptance-disposable-content-only",
                "availability": "unavailable",
                "availability_reason": "acceptance_fixture_no_platform_account",
                "public_observation_status": "not_started",
                "user_confirmation": {
                    "actor_user_id": str(actor.id),
                    "confirmed_at": now.isoformat(),
                },
            }
        },
    )
    session.add_all([creation, job])
    await session.commit()
    return await _status(session)


async def _cleanup(session) -> dict[str, object]:
    task_runs = await _task_run_count(session)
    if task_runs:
        raise RuntimeError(
            f"Refusing cleanup because {task_runs} TaskRun row(s) reference {JOB_ID}"
        )
    job = await session.get(PublishingJob, JOB_ID)
    if job is not None:
        await session.delete(job)
    creation = await session.get(Creation, CREATION_ID)
    if creation is not None:
        await session.delete(creation)
    await session.commit()
    return await _status(session)


async def main(action: str) -> None:
    async with async_session_factory() as session:
        if action == "create":
            result = await _create(session)
        elif action == "cleanup":
            result = await _cleanup(session)
        else:
            result = await _status(session)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("create", "status", "cleanup"))
    args = parser.parse_args()
    asyncio.run(main(args.action))
