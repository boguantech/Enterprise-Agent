import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep
from app.application.account_context_service import (
    enforce_request_workspace_id,
    ensure_scope_access,
)
from app.application.strategy_unit_service import StrategyUnitService
from app.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.strategy_unit import StrategyUnitCreate, StrategyUnitResponse, StrategyUnitUpdate

router = APIRouter(prefix="/strategy-units", tags=["strategy-units"])


@router.post("", response_model=StrategyUnitResponse, status_code=201)
async def create_strategy_unit(
    data: StrategyUnitCreate, request: Request, db: AsyncSession = Depends(get_db)
):
    # The offer is the authoritative scope anchor; the body workspace_id must
    # resolve to the caller's own Workspace for non-global-admin accounts.
    await ensure_scope_access(db, request, scope_type="offer", scope_id=data.offer_id)
    workspace_id = await enforce_request_workspace_id(db, request, data.workspace_id)
    data = data.model_copy(update={"workspace_id": workspace_id})
    svc = StrategyUnitService(db)
    return await svc.create(data)


@router.get("", response_model=PaginatedResponse[StrategyUnitResponse])
async def list_strategy_units(
    pagination: PaginationDep,
    request: Request,
    offer_id: uuid.UUID | None = Query(None),
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    # Non-admins are pinned to their own Workspace; global admins keep the
    # existing all-Workspace semantics when no explicit header is supplied.
    scoped_workspace_id = await enforce_request_workspace_id(db, request, workspace_id)
    svc = StrategyUnitService(db)
    items, total = await svc.list(
        offer_id=offer_id, workspace_id=scoped_workspace_id, **pagination
    )
    return PaginatedResponse(items=await svc.project_topic_counts(items), total=total, **pagination)


@router.get("/{unit_id}", response_model=StrategyUnitResponse)
async def get_strategy_unit(
    unit_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)
):
    svc = StrategyUnitService(db)
    unit = await svc.get(unit_id)
    await enforce_request_workspace_id(db, request, unit.workspace_id)
    return (await svc.project_topic_counts([unit]))[0]


@router.patch("/{unit_id}", response_model=StrategyUnitResponse)
async def update_strategy_unit(
    unit_id: uuid.UUID,
    data: StrategyUnitUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = StrategyUnitService(db)
    unit = await svc.get(unit_id)
    await enforce_request_workspace_id(db, request, unit.workspace_id)
    updated = await svc.update(unit_id, data)
    return (await svc.project_topic_counts([updated]))[0]


@router.delete("/{unit_id}", status_code=204)
async def delete_strategy_unit(
    unit_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)
):
    svc = StrategyUnitService(db)
    unit = await svc.get(unit_id)
    await enforce_request_workspace_id(db, request, unit.workspace_id)
    await svc.delete(unit_id)
