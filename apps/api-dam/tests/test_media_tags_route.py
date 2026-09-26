"""Route-level regression for ``PATCH /media/{id}/tags``.

The handler commits the tag change and the outbox event *before* serialising
the projection. Without eager-loaded ``tags`` the serialisation raises
``MissingGreenlet`` inside the async session, so the caller saw HTTP 500 while
the write had already landed — a retry then emitted a duplicate
``media.tags_changed``. This test drives the real route against a real async
SQLAlchemy session (SQLite with the ``dam`` schema attached) so both the
serialisation precondition and the contract projection are exercised.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from database import get_db
from dependencies.auth import get_current_user_or_service
from dependencies.service_auth import verify_content_hmac
from main import app
from models.media_file import MediaFile, MediaTag, TagDimension, TagOption
from models.user import User, Workspace, WorkspaceMember

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def route_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _attach_dam_schema(dbapi_connection, _record):
        dbapi_connection.execute("ATTACH DATABASE ':memory:' AS dam")

    from models.base import Base
    import models  # noqa: F401  (register every mapped class before create_all)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _seed(session):
    now = datetime.now(timezone.utc)
    workspace = Workspace(id=uuid.uuid4(), name="tags-route-ws", status="active", created_at=now, updated_at=now)
    actor = User(
        id=uuid.uuid4(),
        email=f"{uuid.uuid4()}@example.test",
        display_name="Tags Route Actor",
        is_super_admin=False,
        status="active",
        created_at=now,
        updated_at=now,
    )
    session.add_all([workspace, actor])
    await session.flush()
    session.add(
        WorkspaceMember(
            id=uuid.uuid4(),
            user_id=actor.id,
            workspace_id=workspace.id,
            dam_role="dam_editor",
            created_at=now,
            updated_at=now,
        )
    )
    media = MediaFile(
        id=uuid.uuid4(),
        workspace_id=workspace.id,
        title="tags-route-media",
        original_filename="tags-route.png",
        storage_key="tags-route/tags-route.png",
        file_type="image",
        mime_type="image/png",
        file_size=1024,
        uploaded_by=actor.id,
        custom_tags=[],
        created_at=now,
        updated_at=now,
        checksum="tags-route-checksum",
        etag="tags-route-etag",
        resource_version=1,
        availability="available",
    )
    dimension = TagDimension(
        id=uuid.uuid4(),
        workspace_id=workspace.id,
        name="场景",
        is_system=False,
        ai_prompt="",
        order=0,
        created_at=now,
        updated_at=now,
    )
    session.add_all([media, dimension])
    await session.flush()
    option = TagOption(
        id=uuid.uuid4(),
        dimension_id=dimension.id,
        value="户外",
        ai_style_prompt="",
        order=0,
        created_at=now,
        updated_at=now,
    )
    session.add(option)
    await session.commit()
    return workspace, actor, media, option


async def test_tag_write_returns_the_committed_projection_without_a_lazy_load_failure(route_db):
    maker = route_db
    async with maker() as seed_session:
        workspace, actor, media, option = await _seed(seed_session)

    # Mirror the production request boundary: a fresh session per request, so
    # the handler's optioned SELECT is what actually loads the instance.
    async def _session_override():
        async with maker() as request_session:
            yield request_session

    app.dependency_overrides[get_db] = _session_override
    app.dependency_overrides[verify_content_hmac] = lambda: "content"
    app.dependency_overrides[get_current_user_or_service] = lambda: actor
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://dam.test") as client:
            response = await client.patch(
                f"/api/v1/dam/{workspace.id}/media/{media.id}/tags",
                params={"actor_id": str(actor.id)},
                json={"tag_option_ids": [str(option.id)], "city": ""},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200, response.text
    payload = response.json()["data"]
    assert [tag["value"] for tag in payload["tags"]] == ["户外"]
    # The contract projection never exposes storage keys or resolved URLs.
    assert "storage_key" not in payload
    assert "preview_url" not in payload

    async with maker() as verify_session:
        stored = await verify_session.get(MediaFile, media.id)
        assert stored.resource_version == 2
