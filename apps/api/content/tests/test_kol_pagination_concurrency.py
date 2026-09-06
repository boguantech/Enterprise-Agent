from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.api.ai import (
    _apply_kol_profile_filters,
    create_kol_profile,
    create_workspace_kol_relation,
)
from app.models.kol_profile import KOLProfile
from app.schemas.ai import KOLProfileCreate, WorkspaceKOLRelationCreate


def _compiled(statement) -> str:
    return str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )


def test_kol_inactive_filter_is_applied_before_pagination_and_count():
    rows = select(KOLProfile)
    count = select(func.count()).select_from(KOLProfile)

    filtered_rows, filtered_count = _apply_kol_profile_filters(
        rows,
        count,
        platform=None,
        niche=None,
        q=None,
        active_only=False,
        activity="inactive",
    )

    assert "kol_profiles.is_active IS false" in _compiled(filtered_rows)
    assert "kol_profiles.is_active IS false" in _compiled(filtered_count)


def test_kol_all_activity_keeps_backward_compatible_unfiltered_result_set():
    rows = select(KOLProfile)
    count = select(func.count()).select_from(KOLProfile)

    filtered_rows, filtered_count = _apply_kol_profile_filters(
        rows,
        count,
        platform=None,
        niche=None,
        q=None,
        active_only=True,
        activity="all",
    )

    assert "WHERE kol_profiles.is_active" not in _compiled(filtered_rows)
    assert "WHERE kol_profiles.is_active" not in _compiled(filtered_count)


class _ConflictingSession:
    def __init__(self, *, profile=None):
        self.profile = profile
        self.rolled_back = False

    def add(self, _value):
        return None

    async def get(self, model, _entity_id):
        if model is KOLProfile:
            return self.profile
        return None

    async def flush(self):
        raise IntegrityError("INSERT", {}, RuntimeError("unique constraint"))

    async def rollback(self):
        self.rolled_back = True


@pytest.mark.asyncio
async def test_duplicate_kol_profile_is_a_stable_conflict():
    session = _ConflictingSession()
    payload = KOLProfileCreate(
        platform="acceptance-platform",
        handle="acceptance-handle",
        display_name="acceptance-profile",
        niche="acceptance-niche",
    )

    with pytest.raises(HTTPException) as caught:
        await create_kol_profile(payload, db=session, _admin=object())

    assert caught.value.status_code == 409
    assert caught.value.detail == "KOL profile already exists"
    assert session.rolled_back is True


@pytest.mark.asyncio
async def test_duplicate_workspace_kol_relation_is_a_stable_conflict(monkeypatch):
    workspace_id = uuid4()
    profile_id = uuid4()
    session = _ConflictingSession(profile=SimpleNamespace(id=profile_id))

    async def allow_workspace(_db, _request, requested_workspace_id):
        return requested_workspace_id

    monkeypatch.setattr(
        "app.api.ai.enforce_request_workspace_id",
        allow_workspace,
    )
    payload = WorkspaceKOLRelationCreate(
        workspace_id=workspace_id,
        kol_profile_id=profile_id,
    )

    with pytest.raises(HTTPException) as caught:
        await create_workspace_kol_relation(
            payload,
            request=SimpleNamespace(),
            db=session,
        )

    assert caught.value.status_code == 409
    assert caught.value.detail == "Workspace-KOL relation already exists"
    assert session.rolled_back is True
