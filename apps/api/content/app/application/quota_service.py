from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError
from app.models.account_quota_policy import AccountQuotaPolicy
from app.models.content_audit_record import ContentAuditRecord
from app.models.usage_event import UsageEvent
from app.models.user import User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _truncate(text: str | None, limit: int = 600) -> str | None:
    if not text:
        return None
    cleaned = " ".join(str(text).split())
    return cleaned[:limit]


@dataclass
class QuotaUsageSnapshot:
    limit: int | None
    used_today: int


def _capability_limit_field(capability: str) -> str | None:
    return {
        "image_gen": "daily_image_requests",
        "video_gen": "daily_video_requests",
        "avatar_video": "daily_video_requests",
        "tts": "daily_tts_characters",
    }.get(capability)


async def get_user_quota_policy(db: AsyncSession, user: User | None) -> AccountQuotaPolicy | None:
    if not user or not user.quota_policy_id:
        return None
    return await db.get(AccountQuotaPolicy, user.quota_policy_id)


async def get_today_usage_snapshot(
    db: AsyncSession,
    *,
    user: User | None,
    capability: str,
) -> QuotaUsageSnapshot:
    policy = await get_user_quota_policy(db, user)
    if not policy:
        return QuotaUsageSnapshot(limit=None, used_today=0)
    limit_field = _capability_limit_field(capability)
    if not limit_field:
        return QuotaUsageSnapshot(limit=None, used_today=0)
    start_of_day = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    stmt: Select = select(func.coalesce(func.sum(UsageEvent.request_units), 0)).where(
        UsageEvent.account_id == user.id,
        UsageEvent.capability == capability,
        UsageEvent.created_at >= start_of_day,
    )
    used_today = int((await db.execute(stmt)).scalar_one() or 0)
    return QuotaUsageSnapshot(limit=getattr(policy, limit_field), used_today=used_today)


async def enforce_quota(
    db: AsyncSession,
    *,
    user: User | None,
    capability: str,
    request_units: int,
) -> QuotaUsageSnapshot:
    snapshot = await get_today_usage_snapshot(db, user=user, capability=capability)
    if snapshot.limit is not None and snapshot.used_today + request_units > snapshot.limit:
        raise AppError(
            "QUOTA_EXCEEDED",
            f"{capability} daily quota exceeded ({snapshot.used_today}/{snapshot.limit})",
            403,
        )
    return snapshot


async def create_usage_event(
    db: AsyncSession,
    *,
    user: User | None,
    workspace_id: uuid.UUID | None,
    capability: str,
    preset_id: uuid.UUID | None = None,
    provider_code: str | None = None,
    model_code: str | None = None,
    request_units: int = 1,
    output_units: int = 0,
    status: str = "submitted",
    object_type: str | None = None,
    object_id: uuid.UUID | None = None,
    usage_ref: str | None = None,
    detail_json: dict | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> UsageEvent:
    if usage_ref:
        existing = await db.execute(
            select(UsageEvent).where(
                UsageEvent.workspace_id == workspace_id,
                UsageEvent.usage_ref == usage_ref.strip(),
            ).limit(1)
        )
        existing_event = existing.scalar_one_or_none()
        if existing_event is not None:
            return existing_event
    event = UsageEvent(
        account_id=user.id if user else None,
        workspace_id=workspace_id,
        capability=capability,
        preset_id=preset_id,
        provider_code=provider_code,
        model_code=model_code,
        request_units=request_units,
        output_units=output_units,
        status=status,
        error_code=error_code,
        object_type=object_type,
        object_id=object_id,
        usage_ref=usage_ref.strip()[:160] if usage_ref else None,
        detail_json=detail_json,
        error_message=error_message,
    )
    db.add(event)
    await db.flush()
    return event


async def finalize_usage_event(
    db: AsyncSession,
    event: UsageEvent | None,
    *,
    status: str,
    output_units: int = 0,
    error_code: str | None = None,
    error_message: str | None = None,
    usage_ref: str | None = None,
) -> None:
    if not event:
        return
    event.status = status
    event.output_units = output_units
    event.error_code = error_code
    event.error_message = error_message
    if usage_ref is not None:
        event.usage_ref = usage_ref
    await db.flush()


async def create_content_audit_record(
    db: AsyncSession,
    *,
    user: User | None,
    workspace_id: uuid.UUID | None,
    capability: str | None,
    object_type: str,
    object_id: uuid.UUID | None = None,
    status: str = "created",
    request_summary: str | None = None,
    output_summary: str | None = None,
    moderation_flags: dict | None = None,
    operator_notes: str | None = None,
) -> ContentAuditRecord:
    record = ContentAuditRecord(
        account_id=user.id if user else None,
        workspace_id=workspace_id,
        capability=capability,
        object_type=object_type,
        object_id=object_id,
        status=status,
        request_summary=_truncate(request_summary),
        output_summary=_truncate(output_summary),
        moderation_flags=moderation_flags,
        operator_notes=operator_notes,
    )
    db.add(record)
    await db.flush()
    return record


def summarize_text_payload(payload: str | None, *, limit: int = 600) -> str | None:
    return _truncate(payload, limit=limit)
