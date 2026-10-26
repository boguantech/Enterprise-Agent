"""Production review handler: cycle identity, replay, and stale commands."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from routers import review_tasks as route
from schemas.review_task import ReviewTaskReviewRequest
from models.review_task import ReviewTask
from routers import upload_tasks as uploads
from schemas.upload_task import UploadTaskCreateRequest


@pytest.mark.asyncio
async def test_saved_response_replays_without_reading_or_mutating_new_cycle():
    request = Request({'type': 'http'})
    saved = {'data': {'status': 'approved', 'task_version': 2}}
    request.state.replay_response = saved
    db = SimpleNamespace(execute=AsyncMock())
    response = await route.execute_review(uuid4(), uuid4(),
        ReviewTaskReviewRequest(action='approve', expected_task_version=1),
        request, SimpleNamespace(id=uuid4()), db)
    assert response == saved
    db.execute.assert_not_awaited()
    response = await uploads.create_upload_task(uuid4(), UploadTaskCreateRequest(filename='stub.png'),
        request, SimpleNamespace(id=uuid4()), db)
    assert response == saved
    response = await uploads.confirm_upload_task(request, uuid4(), uuid4(), db)
    assert response == saved
    response = await uploads.renew_upload_policy(request, uuid4(), uuid4(), db)
    assert response == saved
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_stale_command_does_not_approve_current_cycle(monkeypatch):
    task = SimpleNamespace(id=uuid4(), workspace_id=uuid4(), status='pending_review', task_version=14)
    db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: task)), commit=AsyncMock())
    monkeypatch.setattr(route, 'authorize_signed_actor', AsyncMock(return_value=SimpleNamespace(dam_role='dam_operator')))
    with pytest.raises(HTTPException) as error:
        await route.execute_review(task.workspace_id, task.id,
            ReviewTaskReviewRequest(action='approve', expected_task_version=1),
            Request({'type': 'http'}), SimpleNamespace(id=uuid4()), db)
    assert error.value.status_code == 409
    assert error.value.detail == 'REVIEW_VERSION_CONFLICT'
    assert task.status == 'pending_review'
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_review_fact_and_safe_receipt_commit_together(monkeypatch):
    actor_id, workspace_id = uuid4(), uuid4()
    task = ReviewTask(id=uuid4(), workspace_id=workspace_id, target_id=uuid4(),
        target_type='script', source_domain='dam', status='pending_review',
        display_title='stub-script', display_summary='stub-body',
        task_version=3, resource_version=3, snapshot_hash='', snapshot_schema_version='',
        snapshot_json={}, attachment_refs=[], created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc))
    script = SimpleNamespace(status='pending_review')
    receipt = SimpleNamespace(response_status=None, safe_response_json=None)
    request = Request({'type': 'http'})
    request.state.idempotency_receipt = receipt
    results = iter([task, script])
    async def execute(statement):
        value = next(results)
        return SimpleNamespace(scalar_one_or_none=lambda: value)
    async def commit():
        assert receipt.safe_response_json['data']['task_version'] == 4
        assert receipt.safe_response_json['data']['status'] == 'approved'
        assert script.status == 'approved'
    db = SimpleNamespace(execute=execute, flush=AsyncMock(), refresh=AsyncMock(), commit=AsyncMock(side_effect=commit))
    monkeypatch.setattr(route, 'authorize_signed_actor', AsyncMock(return_value=SimpleNamespace(dam_role='dam_operator')))
    response = await route.execute_review(workspace_id, task.id,
        ReviewTaskReviewRequest(action='approve', expected_task_version=3), request,
        SimpleNamespace(id=actor_id), db)
    assert response['data']['task_version'] == 4
    db.commit.assert_awaited_once()
