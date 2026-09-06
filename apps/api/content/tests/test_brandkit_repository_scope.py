from __future__ import annotations

from uuid import uuid4

import pytest

from app.infrastructure.brandkit_repo import BrandKitRepository


class _ScalarResult:
    def scalar_one(self):
        return 0


class _RowsResult:
    class _Scalars:
        def all(self):
            return []

    def scalars(self):
        return self._Scalars()


class _CaptureSession:
    def __init__(self):
        self.statements = []

    async def execute(self, statement):
        self.statements.append(statement)
        return _ScalarResult() if len(self.statements) == 1 else _RowsResult()


@pytest.mark.asyncio
async def test_offer_scope_list_does_not_add_conflicting_workspace_scope_filter():
    session = _CaptureSession()
    offer_id = uuid4()
    workspace_id = uuid4()

    items, total = await BrandKitRepository(session).list(
        scope_type="offer",
        scope_id=offer_id,
        workspace_id=workspace_id,
    )

    assert items == []
    assert total == 0
    for statement in session.statements:
        params = statement.compile().params
        assert offer_id in params.values()
        assert workspace_id not in params.values()
