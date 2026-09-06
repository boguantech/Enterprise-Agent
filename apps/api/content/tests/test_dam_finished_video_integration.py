from __future__ import annotations

import copy
import os
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.adapters.dam_contract import DamContractError
from app.application.publishing_service import PublishingService
from app.config import settings
from app.exceptions import ConflictError
from app.models.account_quota_policy import AccountQuotaPolicy
from app.models.creation import Creation
from app.models.publishing_job import PublishingJob
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.dam_integration import DamActorBinding, DamFinishedVideoProjection


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


@pytest.fixture
async def video_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in (
            Workspace.__table__,
            AccountQuotaPolicy.__table__,
            User.__table__,
            Creation.__table__,
            PublishingJob.__table__,
        ):
            await connection.run_sync(table.create)
    try:
        yield session_factory
    finally:
        await engine.dispose()


def _enable_real(monkeypatch):
    monkeypatch.setattr(settings, "DAM_INTEGRATION_MODE", "real")
    monkeypatch.setattr(settings, "DAM_API_BASE", "https://dam.example.test")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_KEY_ID", "current")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_SECRET", "current-secret")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_KEY_ID", "previous")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_SECRET", "previous-secret")
    monkeypatch.setattr(settings, "CONTENT_API_EMBEDDED_WORKER", False)
    monkeypatch.setattr(settings, "DAM_CONTRACT_PROBE_VERIFIED", True)
    monkeypatch.setattr(
        "app.adapters.dam_contract.read_worker_runtime_readiness",
        lambda: {
            "worker_ready": True,
            "worker_id": "content-worker-browser",
            "worker_instance_id": "test-worker-instance",
        },
    )


async def _seed(session):
    now = datetime.now(timezone.utc)
    workspace = Workspace(
        name="Workspace",
        dam_workspace_id=uuid4(),
        dam_binding_enabled=True,
        dam_binding_verified_at=now,
    )
    session.add(workspace)
    await session.flush()
    user = User(
        email=f"{uuid4()}@example.test",
        hashed_password="x",
        workspace_id=workspace.id,
        dam_actor_id=uuid4(),
        dam_binding_enabled=True,
        dam_binding_verified_at=now,
    )
    source_hash = "a" * 64
    source = PublishingJob(
        workspace_id=workspace.id,
        creation_id=uuid4(),
        review_channel_id=None,
        dispatch_channel_id=None,
        payload_snapshot={
            "creation_id": "",
            "workspace_id": str(workspace.id),
            "title": "Approved script",
            "content": "script",
            "content_type": "script",
            "tags": [],
            "structured_content": {},
        },
        snapshot_hash=source_hash,
        review_status="delivered",
        approval_status="confirmed",
        dispatch_status="not_requested",
        confirmed_at=now,
    )
    source.payload_snapshot["creation_id"] = str(source.creation_id)
    session.add_all([user, source])
    await session.flush()
    return workspace, user, source


def _video(dam_workspace_id, source, **updates):
    now = datetime.now(timezone.utc)
    values = {
        "id": uuid4(),
        "workspace_id": dam_workspace_id,
        "title": "Approved finished video",
        "original_filename": "finished.mp4",
        "mime_type": "video/mp4",
        "file_size": 1000,
        "checksum": "sha256:video",
        "etag": "etag-1",
        "source_script_submission_id": source.id,
        "source_script_snapshot_hash": source.snapshot_hash,
        "review_task_id": uuid4(),
        "review_status": "approved",
        "availability": "available",
        "resource_version": 1,
        "reviewed_at": now,
        "created_at": now,
        "updated_at": now,
    }
    values.update(updates)
    return DamFinishedVideoProjection(**values)


@pytest.mark.asyncio
async def test_finished_video_creates_new_confirmed_job_without_mutating_script(video_db, monkeypatch):
    _enable_real(monkeypatch)
    async with video_db() as session:
        workspace, user, source = await _seed(session)
        original_source = copy.deepcopy(source.payload_snapshot)
        video = _video(workspace.dam_workspace_id, source)

        class StubClient:
            async def get_video(self, **_kwargs):
                return video

        monkeypatch.setattr(
            "app.application.publishing_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        job = await PublishingService(session).create_job_from_dam_finished_video(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            video_id=video.id,
        )

        assert job.id != source.id
        assert job.review_channel_id is None
        assert job.approval_status == "confirmed"
        assert job.review_status == "delivered"
        assert job.payload_snapshot["content_type"] == "video"
        assert job.remote_refs["dam_finished_video"]["id"] == str(video.id)
        assert source.payload_snapshot == original_source
        assert source.approval_status == "confirmed"

        with pytest.raises(ConflictError, match="already has"):
            await PublishingService(session).create_job_from_dam_finished_video(
                local_user_id=user.id,
                local_workspace_id=workspace.id,
                video_id=video.id,
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "updates,code",
    [
        ({"availability": "deleted"}, "SOURCE_UNAVAILABLE"),
        ({"review_status": "rejected"}, "SOURCE_UNAVAILABLE"),
        ({"workspace_id": uuid4()}, "WORKSPACE_MISMATCH"),
        ({"source_script_snapshot_hash": "b" * 64}, "SOURCE_SCRIPT_INVALID"),
    ],
)
async def test_finished_video_rejects_invalid_source(video_db, monkeypatch, updates, code):
    _enable_real(monkeypatch)
    async with video_db() as session:
        workspace, user, source = await _seed(session)
        video = _video(workspace.dam_workspace_id, source, **updates)

        class StubClient:
            async def get_video(self, **_kwargs):
                return video

        monkeypatch.setattr(
            "app.application.publishing_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        with pytest.raises(DamContractError, match=code):
            await PublishingService(session).create_job_from_dam_finished_video(
                local_user_id=user.id,
                local_workspace_id=workspace.id,
                video_id=video.id,
            )


@pytest.mark.asyncio
async def test_finished_video_execution_rechecks_binding_and_frozen_version(monkeypatch):
    _enable_real(monkeypatch)
    local_user_id = uuid4()
    local_workspace_id = uuid4()
    dam_workspace_id = uuid4()
    source = SimpleNamespace(id=uuid4(), snapshot_hash="a" * 64)
    frozen = _video(dam_workspace_id, source)
    drifted = frozen.model_copy(
        update={
            "resource_version": 2,
            "etag": "etag-2",
            "updated_at": datetime.now(timezone.utc),
        }
    )
    binding = DamActorBinding(
        local_user_id=local_user_id,
        local_workspace_id=local_workspace_id,
        dam_actor_id=uuid4(),
        dam_workspace_id=dam_workspace_id,
        verified_at=datetime.now(timezone.utc),
    )
    job = SimpleNamespace(
        id=uuid4(),
        workspace_id=local_workspace_id,
        creation_id=uuid4(),
        approval_status="confirmed",
        remote_refs={"dam_finished_video": frozen.model_dump(mode="json")},
        payload_snapshot={},
    )
    account = SimpleNamespace(
        id=uuid4(),
        workspace_id=local_workspace_id,
        platform="xiaohongshu",
        is_active=True,
        last_verified_at=datetime.now(timezone.utc),
        permissions_json={"allowed_modes": ["draft"]},
    )

    class StubClient:
        async def get_video(self, **_kwargs):
            return drifted

    monkeypatch.setattr(
        "app.application.publishing_service.dam_binding_resolver.resolve",
        AsyncMock(return_value=binding),
    )
    monkeypatch.setattr(
        "app.application.publishing_service.get_dam_contract_client",
        lambda: StubClient(),
    )
    enqueue = AsyncMock()
    monkeypatch.setattr("app.application.task_service.enqueue_task", enqueue)

    with pytest.raises(DamContractError, match="SOURCE_VERSION_CONFLICT"):
        await PublishingService(SimpleNamespace()).submit_external_execution_task(
            job=job,
            platform_account=account,
            mode="draft",
            requested_by_user_id=local_user_id,
        )

    enqueue.assert_not_awaited()
