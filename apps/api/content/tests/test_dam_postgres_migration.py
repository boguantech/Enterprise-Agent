from __future__ import annotations

import asyncio
import importlib.util
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.review_list import _load_review_batch_creations
from app.models.asset import Asset
from app.models.creation import Creation
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.models.user import User
from app.models.workspace import Workspace

POSTGRES_URL = os.environ.get("CONTENT_DAM_POSTGRES_URL")
pytestmark = pytest.mark.skipif(
    not POSTGRES_URL,
    reason="CONTENT_DAM_POSTGRES_URL is required for isolated PostgreSQL migration tests",
)


@pytest.mark.asyncio
async def test_expand_schema_preserves_history_and_enforces_dam_uniqueness() -> None:
    assert POSTGRES_URL is not None
    engine = create_async_engine(POSTGRES_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    now = datetime.now(timezone.utc)
    try:
        async with session_factory() as session:
            workspace = Workspace(name=f"migration-{uuid4()}")
            session.add(workspace)
            await session.flush()
            user = User(
                email=f"{uuid4()}@example.test",
                hashed_password="test",
                workspace_id=workspace.id,
            )
            creation = Creation(
                workspace_id=workspace.id,
                title="Historical",
                content="body",
                content_type="article",
            )
            session.add_all([user, creation])
            await session.flush()
            source_id = str(uuid4())
            asset = Asset(
                scope_type="workspace",
                scope_id=workspace.id,
                asset_type="image",
                file_name="source.png",
                source_domain="dam",
                source_resource_id=source_id,
            )
            job = PublishingJob(
                workspace_id=workspace.id,
                creation_id=creation.id,
                payload_snapshot={"legacy": True},
                snapshot_hash=None,
                status="queued",
            )
            task = TaskRun(
                task_type="dam.review.submit",
                unique_key=f"migration:{uuid4()}",
                params={},
                status="pending",
            )
            nonce = uuid4()
            receipt = InboundDamReceipt(
                service_id="dam",
                key_id="current",
                nonce=nonce,
                request_body_hash="a" * 64,
                expires_at=now + timedelta(minutes=10),
            )
            session.add_all([asset, job, task, receipt])
            await session.commit()

            assert (await session.get(PublishingJob, job.id)).snapshot_hash is None
            assert (await session.get(User, user.id)).dam_actor_id is None
            assert (await session.get(Workspace, workspace.id)).dam_workspace_id is None

            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    session.add(
                        Asset(
                            scope_type="workspace",
                            scope_id=workspace.id,
                            asset_type="image",
                            file_name="duplicate.png",
                            source_domain="dam",
                            source_resource_id=source_id,
                        )
                    )
                    await session.flush()

            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    session.add(
                        TaskRun(
                            task_type="dam.review.submit",
                            unique_key=task.unique_key,
                            params={},
                            status="running",
                        )
                    )
                    await session.flush()

            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    session.add(
                        InboundDamReceipt(
                            service_id="dam",
                            key_id="current",
                            nonce=nonce,
                            request_body_hash="b" * 64,
                            expires_at=now + timedelta(minutes=10),
                        )
                    )
                    await session.flush()

            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    session.add(
                        User(
                            email=f"{uuid4()}@example.test",
                            hashed_password="test",
                            workspace_id=workspace.id,
                            dam_binding_enabled=True,
                            dam_binding_verified_at=now,
                        )
                    )
                    await session.flush()
    finally:
        await engine.dispose()


def test_expand_migration_requires_reviewed_forward_fix_for_rollback() -> None:
    path = (
        Path(__file__).resolve().parents[1]
        / "alembic/versions/dam3_content_dam_foundation.py"
    )
    spec = importlib.util.spec_from_file_location("dam3_content_dam_foundation", path)
    assert spec is not None and spec.loader is not None
    dam3_content_dam_foundation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dam3_content_dam_foundation)

    with pytest.raises(RuntimeError, match="expand-only"):
        dam3_content_dam_foundation.downgrade()


@pytest.mark.asyncio
async def test_review_batch_row_lock_serializes_concurrent_submit_checks() -> None:
    assert POSTGRES_URL is not None
    engine = create_async_engine(POSTGRES_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    batch_id = uuid4()
    try:
        async with session_factory() as seed:
            workspace = Workspace(name=f"review-lock-{uuid4()}")
            seed.add(workspace)
            await seed.flush()
            creation = Creation(
                workspace_id=workspace.id,
                review_batch_id=batch_id,
                title="Locked",
                content="body",
                content_type="script",
            )
            seed.add(creation)
            await seed.commit()

        async with session_factory() as first, session_factory() as second:
            await _load_review_batch_creations(
                first,
                workspace_id=workspace.id,
                review_batch_id=batch_id,
                lock_for_submit=True,
            )
            waiting = asyncio.create_task(
                _load_review_batch_creations(
                    second,
                    workspace_id=workspace.id,
                    review_batch_id=batch_id,
                    lock_for_submit=True,
                )
            )
            await asyncio.sleep(0.1)
            assert not waiting.done()

            first.add(
                PublishingJob(
                    workspace_id=workspace.id,
                    creation_id=creation.id,
                    payload_snapshot={"locked": True},
                    review_status="queued",
                    approval_status="pending",
                    dispatch_status="not_requested",
                    status="pending",
                )
            )
            await first.commit()
            assert len(await waiting) == 1
            existing = (
                await second.execute(
                    select(PublishingJob).where(
                        PublishingJob.creation_id == creation.id
                    )
                )
            ).scalar_one()
            assert existing.review_status == "queued"
            await second.rollback()
    finally:
        await engine.dispose()
