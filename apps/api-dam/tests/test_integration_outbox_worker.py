import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from workers import process_integration_outbox as worker


class Result:
    def __init__(self, values):
        self._values = values
        self.rowcount = 1

    def scalars(self):
        return self

    def all(self):
        return self._values


class DB:
    def __init__(self, event):
        self.event = event
        self.flushed = 0
        self.committed = False
        self.commit_count = 0
        self.rollback_count = 0

    async def execute(self, statement):
        return Result([self.event])

    async def flush(self):
        self.flushed += 1

    async def commit(self):
        self.committed = True
        self.commit_count += 1

    async def rollback(self):
        self.rollback_count += 1


class ConcurrentDB(DB):
    def __init__(self, event):
        super().__init__(event)
        self.claimed = False

    async def execute(self, statement):
        if self.claimed:
            return Result([])
        self.claimed = True
        return Result([self.event])


@pytest.mark.asyncio
async def test_outbox_worker_retries_with_same_event_identity(monkeypatch):
    event_id = uuid.uuid4()
    event = SimpleNamespace(
        event_id=event_id,
        event_type="review.callback",
        payload_json={"event_id": str(event_id)},
        status="pending",
        next_attempt_at=None,
        locked_until=None,
        lease_token=None,
        attempt_count=0,
        last_error_code="",
        delivered_at=None,
    )
    calls = []

    db = DB(event)

    async def fail_delivery(event_type, payload):
        assert db.committed, "external delivery must start after the claim commit"
        calls.append((event_type, payload["event_id"]))
        return False

    monkeypatch.setattr(worker.content_gateway, "deliver_event", fail_delivery)
    result = await worker.process_pending_outbox_once(
        db, now=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )

    assert result == {"claimed": 1, "delivered": 0, "retryable": 1, "dead_letter": 0}
    assert calls == [("review.callback", str(event_id))]
    assert event.status == "pending"
    assert event.attempt_count == 1
    assert event.next_attempt_at is not None
    assert db.commit_count == 2


@pytest.mark.asyncio
async def test_outbox_worker_marks_dead_letter_after_bounded_attempts(monkeypatch):
    event_id = uuid.uuid4()
    event = SimpleNamespace(
        event_id=event_id,
        event_type="review.callback",
        payload_json={"event_id": str(event_id)},
        status="pending",
        next_attempt_at=None,
        locked_until=None,
        lease_token=None,
        attempt_count=worker.MAX_ATTEMPTS - 1,
        last_error_code="",
        delivered_at=None,
    )

    async def fail_delivery(event_type, payload):
        return False

    monkeypatch.setattr(worker.content_gateway, "deliver_event", fail_delivery)
    result = await worker.process_pending_outbox_once(
        DB(event), now=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )

    assert result["dead_letter"] == 1
    assert event.status == "dead_letter"
    assert event.last_error_code == "DELIVERY_ATTEMPTS_EXHAUSTED"


@pytest.mark.asyncio
async def test_outbox_worker_recovers_expired_lease_without_changing_event_identity(monkeypatch):
    event_id = uuid.uuid4()
    event = SimpleNamespace(
        event_id=event_id,
        event_type="media.availability_changed",
        payload_json={"event_id": str(event_id)},
        status="delivering",
        next_attempt_at=None,
        locked_until=datetime(2025, 1, 1, tzinfo=timezone.utc),
        lease_token=uuid.uuid4(),
        attempt_count=1,
        last_error_code="DELIVERY_RETRYABLE",
        delivered_at=None,
    )

    async def deliver(event_type, payload):
        return True

    monkeypatch.setattr(worker.content_gateway, "deliver_event", deliver)
    result = await worker.process_pending_outbox_once(
        ConcurrentDB(event), now=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )

    assert result == {"claimed": 1, "delivered": 1, "retryable": 0, "dead_letter": 0}
    assert event.event_id == event_id
    assert event.status == "delivered"


@pytest.mark.asyncio
async def test_outbox_worker_concurrent_claim_returns_empty_after_first_claim(monkeypatch):
    event = SimpleNamespace(
        event_id=uuid.uuid4(), event_type="review.callback", payload_json={},
        status="pending", next_attempt_at=None, locked_until=None, lease_token=None,
        attempt_count=0, last_error_code="", delivered_at=None,
    )
    db = ConcurrentDB(event)

    async def deliver(event_type, payload):
        return True

    monkeypatch.setattr(worker.content_gateway, "deliver_event", deliver)
    first = await worker.process_pending_outbox_once(db, now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    second = await worker.process_pending_outbox_once(db, now=datetime(2026, 1, 1, tzinfo=timezone.utc))

    assert first["claimed"] == 1
    assert second == {"claimed": 0, "delivered": 0, "retryable": 0, "dead_letter": 0}
