from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.application.task_service import enqueue_task
from app.application.publishing_snapshot_backfill import backfill_publishing_snapshot_hashes
from app.models.asset import Asset
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


@pytest.fixture
async def foundation_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in (
            Asset.__table__,
            PublishingJob.__table__,
            TaskRun.__table__,
            InboundDamReceipt.__table__,
        ):
            await connection.run_sync(table.create)
    try:
        yield session_factory
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_asset_source_identity_is_unique_within_existing_scope(foundation_db) -> None:
    workspace_id = uuid4()
    async with foundation_db() as session:
        first = Asset(
            scope_type="workspace",
            scope_id=workspace_id,
            asset_type="image",
            file_name="source.jpg",
            source_domain="dam",
            source_resource_id=str(uuid4()),
        )
        session.add(first)
        await session.commit()

        duplicate = Asset(
            scope_type="workspace",
            scope_id=workspace_id,
            asset_type="image",
            file_name="renamed.jpg",
            source_domain=first.source_domain,
            source_resource_id=first.source_resource_id,
        )
        session.add(duplicate)
        with pytest.raises(IntegrityError):
            await session.commit()


@pytest.mark.asyncio
async def test_historical_publishing_job_allows_null_snapshot_hash(foundation_db) -> None:
    async with foundation_db() as session:
        job = PublishingJob(
            workspace_id=uuid4(),
            creation_id=uuid4(),
            payload_snapshot={"legacy": True},
            snapshot_hash=None,
        )
        session.add(job)
        await session.commit()
        loaded = await session.get(PublishingJob, job.id)

        assert loaded is not None
        assert loaded.snapshot_hash is None
        assert loaded.payload_snapshot == {"legacy": True}


@pytest.mark.asyncio
async def test_snapshot_hash_backfill_changes_only_missing_hash(foundation_db) -> None:
    async with foundation_db() as session:
        job = PublishingJob(
            workspace_id=uuid4(),
            creation_id=uuid4(),
            payload_snapshot={"legacy": True},
            snapshot_hash=None,
            review_status="delivered",
            approval_status="confirmed",
            status="confirmed",
        )
        session.add(job)
        await session.flush()
        dry_run = await backfill_publishing_snapshot_hashes(session, apply=False)
        assert dry_run.scanned_count == 1
        assert job.snapshot_hash is None
        applied = await backfill_publishing_snapshot_hashes(session, apply=True)
        assert applied.changed_count == 1
        assert len(job.snapshot_hash or "") == 64
        assert job.payload_snapshot == {"legacy": True}
        assert job.review_status == "delivered"
        assert job.approval_status == "confirmed"
        assert job.status == "confirmed"


@pytest.mark.asyncio
async def test_receipt_has_separate_nonce_and_event_uniqueness_and_expiry(
    foundation_db,
) -> None:
    now = datetime.now(timezone.utc)
    nonce = uuid4()
    event_id = uuid4()
    async with foundation_db() as session:
        session.add_all(
            [
                InboundDamReceipt(
                    service_id="dam",
                    key_id="current",
                    nonce=nonce,
                    event_id=None,
                    request_body_hash="a" * 64,
                    expires_at=now + timedelta(minutes=10),
                ),
                InboundDamReceipt(
                    service_id="dam",
                    key_id="current",
                    nonce=None,
                    event_id=event_id,
                    dam_workspace_id=uuid4(),
                    request_body_hash="b" * 64,
                    response_status=200,
                    safe_response_json={"data": {"status": "applied"}},
                    expires_at=now + timedelta(days=30),
                ),
            ]
        )
        await session.commit()

        session.add(
            InboundDamReceipt(
                service_id="dam",
                key_id="current",
                nonce=nonce,
                event_id=None,
                request_body_hash="c" * 64,
                expires_at=now + timedelta(minutes=10),
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()


class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class _NestedTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, _type, _value, _traceback):
        return False


@pytest.mark.asyncio
async def test_enqueue_unique_conflict_uses_savepoint_without_outer_rollback() -> None:
    existing = SimpleNamespace(id=uuid4(), status="pending", unique_key="same")

    class FakeSession:
        def __init__(self):
            self.execute_count = 0
            self.rollback_called = False
            self.added = None

        async def execute(self, _statement):
            self.execute_count += 1
            return _ScalarResult(None if self.execute_count == 1 else existing)

        def begin_nested(self):
            return _NestedTransaction()

        def add(self, value):
            self.added = value

        async def flush(self):
            raise IntegrityError("insert", {}, Exception("unique"))

        async def rollback(self):
            self.rollback_called = True

    session = FakeSession()
    result = await enqueue_task(
        session,
        task_type="dam.review.submit",
        unique_key="same",
    )

    assert result is existing
    assert session.rollback_called is False
    assert session.execute_count == 2


def test_foundation_migration_scans_duplicates_and_never_silently_deletes() -> None:
    migration = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "dam3_content_dam_foundation.py"
    ).read_text(encoding="utf-8")

    assert "array_agg(id::text ORDER BY id) AS exact_ids" in migration
    assert "uq_task_runs_active_unique_key" in migration
    assert "uq_assets_scope_dam_source_not_null" in migration
    assert "inbound_dam_receipts" in migration
    assert "DELETE FROM task_runs" not in migration
