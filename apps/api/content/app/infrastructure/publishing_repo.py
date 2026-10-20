from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.publishing_channel import PublishingChannel
from app.models.publishing_job import PublishingJob


class PublishingChannelRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, **kwargs) -> PublishingChannel:
        channel = PublishingChannel(**kwargs)
        self.session.add(channel)
        await self.session.flush()
        return channel

    async def get_by_id(self, channel_id: uuid.UUID) -> PublishingChannel | None:
        return await self.session.get(PublishingChannel, channel_id)

    async def list_by_workspace(
        self,
        workspace_id: uuid.UUID,
        role: str | None = None,
        adapter_type: str | None = None,
    ) -> list[PublishingChannel]:
        stmt = select(PublishingChannel).where(PublishingChannel.workspace_id == workspace_id)
        if role:
            stmt = stmt.where(PublishingChannel.role == role)
        if adapter_type:
            stmt = stmt.where(PublishingChannel.adapter_type == adapter_type)
        stmt = stmt.order_by(PublishingChannel.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, channel_id: uuid.UUID, **kwargs) -> PublishingChannel | None:
        channel = await self.get_by_id(channel_id)
        if not channel:
            return None
        for key, value in kwargs.items():
            if hasattr(channel, key):
                setattr(channel, key, value)
        await self.session.flush()
        return channel

    async def delete(self, channel_id: uuid.UUID) -> bool:
        channel = await self.get_by_id(channel_id)
        if channel is None:
            return False
        await self.session.delete(channel)
        await self.session.flush()
        return True


class PublishingJobRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, **kwargs) -> PublishingJob:
        job = PublishingJob(**kwargs)
        self.session.add(job)
        await self.session.flush()
        return job

    async def get_by_id(self, job_id: uuid.UUID) -> PublishingJob | None:
        return await self.session.get(PublishingJob, job_id)

    async def list_by_workspace(
        self,
        workspace_id: uuid.UUID,
        *,
        status_bucket: str | None = None,
        q: str | None = None,
        source_platform_id: str | None = None,
        platform: str | None = None,
        content_type: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[PublishingJob], int]:
        base = select(PublishingJob).where(PublishingJob.workspace_id == workspace_id)
        count_base = select(func.count()).select_from(PublishingJob).where(
            PublishingJob.workspace_id == workspace_id
        )
        bucket_clause = _status_bucket_clause(status_bucket)
        if bucket_clause is not None:
            base = base.where(bucket_clause)
            count_base = count_base.where(bucket_clause)

        search_clause = _search_clause(q)
        if search_clause is not None:
            base = base.where(search_clause)
            count_base = count_base.where(search_clause)

        source_clause = _source_platform_clause(source_platform_id)
        if source_clause is not None:
            base = base.where(source_clause)
            count_base = count_base.where(source_clause)

        platform_clause = _platform_clause(platform)
        if platform_clause is not None:
            base = base.where(platform_clause)
            count_base = count_base.where(platform_clause)

        type_clause = _content_type_clause(content_type)
        if type_clause is not None:
            base = base.where(type_clause)
            count_base = count_base.where(type_clause)

        total = (await self.session.execute(count_base)).scalar_one()
        # ``created_at`` is not a total order on its own: jobs written in one
        # batch share the timestamp, and Postgres may then return tied rows in any
        # physical order, so the same OFFSET/LIMIT request could yield different
        # rows each call (observed on `/publish/jobs?page=2`: 6 identical requests
        # returned 2 distinct rows). ``id`` makes paging deterministic.
        stmt = (
            base.order_by(PublishingJob.created_at.desc(), PublishingJob.id.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total

    async def update(self, job_id: uuid.UUID, **kwargs) -> PublishingJob | None:
        job = await self.get_by_id(job_id)
        if not job:
            return None
        for key, value in kwargs.items():
            if hasattr(job, key):
                setattr(job, key, value)
        await self.session.flush()
        return job

    async def delete(self, job_id: uuid.UUID) -> bool:
        job = await self.get_by_id(job_id)
        if job is None:
            return False
        await self.session.delete(job)
        await self.session.flush()
        return True


def _status_bucket_clause(bucket: str | None):
    if not bucket:
        return None
    if bucket == "pending":
        return or_(
            PublishingJob.review_status == "queued",
            PublishingJob.dispatch_status == "queued",
        )
    if bucket == "sending":
        return or_(
            PublishingJob.review_status == "sending",
            PublishingJob.dispatch_status == "sending",
        )
    if bucket == "review_queued":
        return PublishingJob.review_status == "queued"
    if bucket == "review_sending":
        return PublishingJob.review_status == "sending"
    if bucket == "awaiting_approval":
        return (
            (PublishingJob.review_status == "delivered")
            & (PublishingJob.approval_status == "pending")
        )
    if bucket == "dispatch_queued":
        return PublishingJob.dispatch_status == "queued"
    if bucket == "dispatch_sending":
        return PublishingJob.dispatch_status == "sending"
    if bucket == "completed":
        return or_(
            (
                (PublishingJob.review_status == "delivered")
                & (PublishingJob.dispatch_channel_id.is_(None))
            ),
            (
                (PublishingJob.review_status == "delivered")
                & (PublishingJob.approval_status == "pending")
            ),
            (PublishingJob.approval_status == "confirmed")
            & (PublishingJob.dispatch_channel_id.is_(None)),
            (PublishingJob.approval_status == "confirmed")
            & (PublishingJob.dispatch_status == "delivered"),
        )
    if bucket == "rejected":
        return PublishingJob.approval_status == "rejected"
    if bucket == "failed":
        return or_(
            PublishingJob.review_status == "failed",
            PublishingJob.dispatch_status == "failed",
        )
    return None


def _search_clause(q: str | None):
    text = (q or "").strip()
    if not text:
        return None
    pattern = f"%{text}%"
    return or_(
        PublishingJob.payload_snapshot["title"].astext.ilike(pattern),
        PublishingJob.payload_snapshot["content"].astext.ilike(pattern),
    )


def _source_platform_clause(source_platform_id: str | None):
    value = (source_platform_id or "").strip()
    if not value:
        return None
    if value == "__none__":
        return PublishingJob.source_platform_id.is_(None)
    return PublishingJob.source_platform_id == value


# Mirrors the publish page's inferPlatform(): the job is attributed to the
# platform its execution actually targeted, then its stored source platform,
# then the platform frozen into the payload snapshot.
def _platform_clause(platform: str | None):
    value = (platform or "").strip()
    if not value:
        return None
    external_platform = PublishingJob.remote_refs["external_execution"]["platform"].astext
    snapshot_platform = PublishingJob.payload_snapshot["source_platform_id"].astext
    return or_(
        external_platform == value,
        (external_platform.is_(None)) & (PublishingJob.source_platform_id == value),
        (external_platform.is_(None))
        & (PublishingJob.source_platform_id.is_(None))
        & (snapshot_platform == value),
    )


# Mirrors the publish page's getCreationType(): the snapshot's frozen
# content_type wins, and a script_writer source with no type counts as a script.
def _content_type_clause(content_type: str | None):
    value = (content_type or "").strip()
    if not value:
        return None
    snapshot_type = PublishingJob.payload_snapshot["content_type"].astext
    source_app = PublishingJob.payload_snapshot["source_app"].astext
    if value == "script":
        return or_(
            snapshot_type == "script",
            snapshot_type.like("script\\_%", escape="\\"),
            (snapshot_type.is_(None)) & (source_app == "script_writer"),
        )
    if value == "article":
        # The publish page displays every type outside its explicit video,
        # script, image and topic branches as 图文. Keep the server filter in
        # lockstep so historical ``general``/``text_post``/``script_text_post``
        # snapshots remain discoverable instead of requiring a data rewrite.
        return or_(
            snapshot_type.is_(None),
            snapshot_type == "",
            snapshot_type.not_in(("video", "script", "image", "topic")),
        )
    return snapshot_type == value
