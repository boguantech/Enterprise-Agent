from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.dam_contract import canonical_json_sha256
from app.models.publishing_job import PublishingJob


class PublishingSnapshotBackfillResult(BaseModel):
    mode: str
    scanned_count: int
    changed_count: int


async def backfill_publishing_snapshot_hashes(
    db: AsyncSession,
    *,
    apply: bool,
    limit: int = 1000,
) -> PublishingSnapshotBackfillResult:
    """Compute only missing hashes; never rewrite snapshots or business state."""
    jobs = (
        await db.execute(
            select(PublishingJob)
            .where(PublishingJob.snapshot_hash.is_(None))
            .order_by(PublishingJob.created_at.asc(), PublishingJob.id.asc())
            .limit(limit)
        )
    ).scalars().all()
    if apply:
        for job in jobs:
            job.snapshot_hash = canonical_json_sha256(job.payload_snapshot or {})
        await db.flush()
    return PublishingSnapshotBackfillResult(
        mode="apply" if apply else "dry-run",
        scanned_count=len(jobs),
        changed_count=len(jobs) if apply else 0,
    )
