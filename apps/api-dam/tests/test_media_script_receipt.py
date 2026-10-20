"""Actual media link route with explicit service/database stubs."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from starlette.requests import Request

from routers import media as route
from schemas.media import MediaScriptLinkRequest


@pytest.mark.asyncio
async def test_link_stores_safe_response_before_commit_and_replays_without_mutation(monkeypatch):
    actor = SimpleNamespace(id=uuid4(), is_super_admin=True)
    media = SimpleNamespace(id=uuid4(), workspace_id=uuid4(), uploaded_by=actor.id)
    script = uuid4()
    receipt = SimpleNamespace(response_status=None, safe_response_json=None)
    request = Request({"type": "http"})
    request.state.idempotency_receipt = receipt
    body = MediaScriptLinkRequest(script_submission_ids=[script], actor_id=actor.id)
    results = iter([None, media])
    events = []

    class StubDB:
        async def execute(self, statement):
            value = next(results)
            return SimpleNamespace(scalar_one_or_none=lambda: value)

        async def commit(self):
            assert receipt.response_status == 200
            assert receipt.safe_response_json["data"]["script_submission_ids"] == [str(script)]
            events.append("commit")

    async def stub_update(*args, **kwargs):
        events.append("update")

    monkeypatch.setattr(route.media_service, "update_media_scripts", stub_update)
    monkeypatch.setattr(route.media_service, "list_media_script_ids", AsyncMock(return_value=[script]))
    response = await route.patch_media_scripts(media.workspace_id, media.id, body, request, actor, StubDB())
    assert events == ["update", "commit"]
    assert response["data"]["script_submission_ids"] == [script]

    request.state.replay_response = receipt.safe_response_json
    replay = await route.patch_media_scripts(media.workspace_id, media.id, body, request, actor, None)
    assert replay == receipt.safe_response_json
    assert events == ["update", "commit"]


@pytest.mark.asyncio
async def test_rejected_link_does_not_save_success(monkeypatch):
    from fastapi import HTTPException
    actor = SimpleNamespace(id=uuid4(), is_super_admin=True)
    media = SimpleNamespace(id=uuid4(), workspace_id=uuid4(), uploaded_by=actor.id)
    receipt = SimpleNamespace(response_status=None, safe_response_json=None)
    request = Request({"type": "http"})
    request.state.idempotency_receipt = receipt
    results = iter([None, media])

    async def execute(statement):
        value = next(results)
        return SimpleNamespace(scalar_one_or_none=lambda: value)

    db = SimpleNamespace(execute=execute, commit=AsyncMock())
    monkeypatch.setattr(route.media_service, "update_media_scripts", AsyncMock(side_effect=ValueError("script_not_confirmed")))
    with pytest.raises(HTTPException) as exc:
        await route.patch_media_scripts(media.workspace_id, media.id, MediaScriptLinkRequest(script_submission_ids=[uuid4()], actor_id=actor.id), request, actor, db)
    assert exc.value.status_code == 409
    assert receipt.safe_response_json is None
    db.commit.assert_not_awaited()
