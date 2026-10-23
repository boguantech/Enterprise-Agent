"""204 delete replay and soft-deleted media visibility.

The media list used to return ``availability='deleted'`` rows, while a second
DELETE with the same idempotency key answered ``409 IDEMPOTENCY_IN_PROGRESS``
because a 204 response has no replayable body. Both facts combined made the UI
show a file that was already deleted and then fail every retry.
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from starlette.requests import Request

from routers.media import delete_media, list_media


def _request_with_replay() -> Request:
    request = Request(
        {
            "type": "http",
            "method": "DELETE",
            "path": "/media/x",
            "query_string": b"",
            "headers": [],
        }
    )
    request.state.replay_response = {}
    return request


@pytest.mark.asyncio
async def test_delete_media_replays_204_without_touching_the_database():
    class DB:
        async def execute(self, _statement):
            raise AssertionError("replayed delete must not execute domain work")

        async def commit(self):
            raise AssertionError("replayed delete must not commit")

    response = await delete_media(
        uuid.uuid4(),
        uuid.uuid4(),
        SimpleNamespace(id=uuid.uuid4()),
        _request_with_replay(),
        DB(),
    )

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_media_list_excludes_deleted_rows_by_default():
    statements = []

    class Result:
        def scalar_one(self):
            return 0

        def scalars(self):
            return self

        def all(self):
            return []

    class DB:
        async def execute(self, statement):
            statements.append(statement)
            return Result()

    await list_media(
        uuid.uuid4(), DB(),
        type=None, script_id=None, uploader_id=None, date_from=None, date_to=None,
        q=None, folder_name=None, availability=None, updated_after=None,
        script_submission_id=None, page=1, page_size=20,
    )

    compiled = " ".join(str(statement.compile(compile_kwargs={"literal_binds": True})) for statement in statements)
    assert "availability != 'deleted'" in compiled


@pytest.mark.asyncio
async def test_media_list_can_still_ask_for_deleted_rows_explicitly():
    statements = []

    class Result:
        def scalar_one(self):
            return 0

        def scalars(self):
            return self

        def all(self):
            return []

    class DB:
        async def execute(self, statement):
            statements.append(statement)
            return Result()

    await list_media(
        uuid.uuid4(), DB(),
        type=None, script_id=None, uploader_id=None, date_from=None, date_to=None,
        q=None, folder_name=None, availability="deleted", updated_after=None,
        script_submission_id=None, page=1, page_size=20,
    )

    compiled = " ".join(str(statement.compile(compile_kwargs={"literal_binds": True})) for statement in statements)
    assert "availability = 'deleted'" in compiled
