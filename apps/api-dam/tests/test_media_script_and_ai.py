import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from models.media_file import MediaFile
from services.media_service import update_media_scripts
from workers import process_ai_tagging


class Gateway:
    def __init__(self, projection):
        self.projection = projection

    async def get_script_detail(self, workspace_id, script_id):
        return self.projection


class DB:
    def __init__(self):
        self.deleted = False
        self.items = []

    async def execute(self, statement):
        self.deleted = True
        return SimpleNamespace()

    def add_all(self, values):
        self.items.extend(values)

    async def flush(self):
        return None


@pytest.mark.asyncio
async def test_media_script_relation_requires_confirmed_same_workspace():
    workspace_id = uuid.uuid4()
    media = SimpleNamespace(id=uuid.uuid4(), workspace_id=workspace_id)
    db = DB()
    with pytest.raises(ValueError, match="script_not_confirmed"):
        await update_media_scripts(
            db,
            media,
            [uuid.uuid4()],
            gateway=Gateway(
                {
                    "workspace_id": str(workspace_id),
                    "approval_status": "rejected",
                    "snapshot_hash": "a" * 64,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            ),
        )


@pytest.mark.asyncio
async def test_media_script_relation_persists_observed_contract_projection():
    workspace_id = uuid.uuid4()
    script_id = uuid.uuid4()
    media = SimpleNamespace(id=uuid.uuid4(), workspace_id=workspace_id)
    db = DB()
    updated_at = datetime.now(timezone.utc).isoformat()
    await update_media_scripts(
        db,
        media,
        [script_id],
        gateway=Gateway(
            {
                "workspace_id": str(workspace_id),
                "approval_status": "confirmed",
                "snapshot_hash": "b" * 64,
                "updated_at": updated_at,
            }
        ),
    )
    assert db.deleted is True
    assert len(db.items) == 1
    assert db.items[0].content_publishing_job_id == script_id
    assert db.items[0].observed_snapshot_hash == "b" * 64


@pytest.mark.asyncio
async def test_ai_lease_persistence_recovery_and_stale_result(tmp_path, monkeypatch):
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from sqlalchemy import select, update
    from datetime import timedelta
    from models.upload_task import UploadTask
    from models.media_file import MediaTag
    import models

    engine = create_async_engine("sqlite+aiosqlite:///" + str(tmp_path / "leases.db"),
                                 execution_options={"schema_translate_map": {"dam": None}})
    async with engine.begin() as conn:
        for table in (MediaFile.__table__, UploadTask.__table__, MediaTag.__table__):
            await conn.run_sync(table.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(process_ai_tagging, "async_session_factory", factory)
    async with factory() as db:
        media = MediaFile(workspace_id=uuid.uuid4(), uploaded_by=uuid.uuid4(),
                          title="lease test", storage_key="lease/image.jpg", file_type="image")
        db.add(media)
        await db.flush()
        task = UploadTask(workspace_id=media.workspace_id, uploaded_by=media.uploaded_by,
                          storage_key=media.storage_key, status="ready", ai_tag_status="pending", media_file_id=media.id)
        db.add(task)
        await db.commit()
        task_id, media_id = task.id, media.id
    try:
        first = await process_ai_tagging.claim_ai_task()
        assert first and first.lease_token
        assert await process_ai_tagging.claim_ai_task() is None
        async with factory() as db:
            await db.execute(update(UploadTask).where(UploadTask.id == task_id).values(
                lease_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
            await db.commit()
        second = await process_ai_tagging.claim_ai_task()
        assert second.lease_token != first.lease_token
        assert not await process_ai_tagging.finish_ai_task(first, tags=["stale"])
        assert await process_ai_tagging.finish_ai_task(second, tags=["visible", "visible"])
        async with factory() as db:
            saved = await db.get(UploadTask, task_id)
            assert saved.ai_tag_status == "completed" and saved.lease_token is None
            tags = (await db.execute(select(MediaTag).where(MediaTag.media_file_id == media_id))).scalars().all()
            assert [(tag.source, tag.tag_text) for tag in tags] == [("vision_llm", "visible")]
    finally:
        await engine.dispose()
