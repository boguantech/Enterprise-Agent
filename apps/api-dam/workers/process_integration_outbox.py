"""Bounded, lease-based delivery for DAM -> Content integration events."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from integrations.content_gateway import content_gateway
from integrations.content_gateway import DeliveryOutcome
from models.integration_outbox import IntegrationOutbox

MAX_ATTEMPTS = 5
LEASE_SECONDS = 60


@dataclass(frozen=True)
class _ClaimedEvent:
    row: IntegrationOutbox
    event_id: uuid.UUID
    event_type: str
    payload: dict
    lease_token: uuid.UUID
    attempt_count: int


def _as_delivery_outcome(value: DeliveryOutcome | bool) -> DeliveryOutcome:
    """Keep older test doubles compatible while the gateway owns classification."""
    if isinstance(value, DeliveryOutcome):
        return value
    return DeliveryOutcome(bool(value), retryable=not bool(value))


async def process_pending_outbox_once(
    db: AsyncSession, *, limit: int = 20, now: datetime | None = None
) -> dict[str, int]:
    now = now or datetime.now(timezone.utc)
    result = await db.execute(
        select(IntegrationOutbox)
        .where(
            or_(
                and_(
                    IntegrationOutbox.status == "pending",
                    or_(IntegrationOutbox.next_attempt_at.is_(None), IntegrationOutbox.next_attempt_at <= now),
                ),
                and_(IntegrationOutbox.status == "delivering", IntegrationOutbox.locked_until <= now),
            )
        )
        .order_by(IntegrationOutbox.created_at.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    events = result.scalars().all()
    claimed: list[_ClaimedEvent] = []
    for event in events:
        lease_token = uuid.uuid4()
        event.status = "delivering"
        event.lease_token = lease_token
        event.locked_until = now + timedelta(seconds=LEASE_SECONDS)
        claimed.append(
            _ClaimedEvent(
                row=event,
                event_id=event.event_id,
                event_type=event.event_type,
                payload=dict(event.payload_json or {}),
                lease_token=lease_token,
                attempt_count=int(event.attempt_count or 0),
            )
        )
    await db.flush()
    await db.commit()

    delivered = failed = dead = 0
    for claimed_event in claimed:
        outcome = _as_delivery_outcome(
            await content_gateway.deliver_event(claimed_event.event_type, claimed_event.payload)
        )
        attempt_count = claimed_event.attempt_count + 1
        values: dict = {
            "attempt_count": attempt_count,
            "lease_token": None,
            "locked_until": None,
        }
        if outcome.delivered:
            values.update(
                status="delivered",
                delivered_at=datetime.now(timezone.utc),
                next_attempt_at=None,
                last_error_code="",
            )
        elif not outcome.retryable or attempt_count >= MAX_ATTEMPTS:
            values.update(
                status="dead_letter",
                next_attempt_at=None,
                last_error_code=outcome.error_code or "DELIVERY_ATTEMPTS_EXHAUSTED",
            )
        else:
            values.update(
                status="pending",
                next_attempt_at=now + timedelta(seconds=min(300, 2 ** attempt_count)),
                last_error_code=outcome.error_code or "DELIVERY_RETRYABLE",
            )

        result = await db.execute(
            update(IntegrationOutbox)
            .where(
                IntegrationOutbox.event_id == claimed_event.event_id,
                IntegrationOutbox.lease_token == claimed_event.lease_token,
            )
            .values(**values)
        )
        if getattr(result, "rowcount", 1) != 1:
            await db.rollback()
            continue
        for key, value in values.items():
            setattr(claimed_event.row, key, value)
        await db.commit()
        if outcome.delivered:
            delivered += 1
        elif not outcome.retryable or attempt_count >= MAX_ATTEMPTS:
            dead += 1
        else:
            failed += 1

    return {"claimed": len(events), "delivered": delivered, "retryable": failed, "dead_letter": dead}
