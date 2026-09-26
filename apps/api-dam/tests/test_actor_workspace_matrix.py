from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from dependencies.service_auth import authorize_signed_actor


class _Result:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class _DB:
    def __init__(self, actor, membership):
        self.actor = actor
        self.membership = membership

    async def get(self, _model, _actor_id):
        return self.actor

    async def execute(self, _statement):
        return _Result(self.membership)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("actor_status", "role", "expected"),
    [
        ("active", "dam_downloader", True),
        ("active", "dam_pending", False),
        ("disabled", "dam_admin", False),
    ],
)
async def test_signed_actor_capability_is_current_and_operation_scoped(actor_status, role, expected):
    actor_id = uuid.uuid4()
    workspace_id = uuid.uuid4()
    db = _DB(
        SimpleNamespace(id=actor_id, status=actor_status),
        SimpleNamespace(user_id=actor_id, workspace_id=workspace_id, dam_role=role),
    )
    if expected:
        membership = await authorize_signed_actor(
            db, workspace_id=workspace_id, actor_id=actor_id, min_role="dam_downloader"
        )
        assert membership.dam_role == role
    else:
        with pytest.raises(HTTPException) as exc:
            await authorize_signed_actor(
                db, workspace_id=workspace_id, actor_id=actor_id, min_role="dam_downloader"
            )
        assert exc.value.status_code == 403
        assert exc.value.detail == "ACTOR_NOT_AUTHORIZED"


@pytest.mark.asyncio
async def test_cross_workspace_membership_fails_closed():
    actor_id = uuid.uuid4()
    requested_workspace = uuid.uuid4()
    db = _DB(
        SimpleNamespace(id=actor_id, status="active"),
        None,
    )
    with pytest.raises(HTTPException) as exc:
        await authorize_signed_actor(
            db,
            workspace_id=requested_workspace,
            actor_id=actor_id,
            min_role="dam_downloader",
        )
    assert exc.value.detail == "ACTOR_NOT_AUTHORIZED"
