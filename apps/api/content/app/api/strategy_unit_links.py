import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep
from app.application.account_context_service import enforce_request_workspace_id
from app.application.strategy_unit_link_service import (
    StrategyUnitAssetLinkService,
    StrategyUnitKnowledgeLinkService,
)
from app.application.strategy_unit_service import StrategyUnitService
from app.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.strategy_unit_link import (
    AssetLinkCreate,
    AssetLinkResponse,
    KnowledgeLinkCreate,
    KnowledgeLinkResponse,
)

router = APIRouter(prefix="/strategy-units/{unit_id}", tags=["strategy-unit-links"])


async def _authorize_unit(db: AsyncSession, request: Request, unit_id: uuid.UUID) -> None:
    """The strategy unit's own Workspace is the scope anchor for every link."""
    unit = await StrategyUnitService(db).get(unit_id)
    await enforce_request_workspace_id(db, request, unit.workspace_id)


# ── Knowledge Links ──────────────────────────────────────────────


@router.post("/knowledge-links", response_model=KnowledgeLinkResponse, status_code=201)
async def create_knowledge_link(
    unit_id: uuid.UUID,
    data: KnowledgeLinkCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _authorize_unit(db, request, unit_id)
    svc = StrategyUnitKnowledgeLinkService(db)
    return await svc.create(unit_id, data)


@router.get("/knowledge-links", response_model=PaginatedResponse[KnowledgeLinkResponse])
async def list_knowledge_links(
    unit_id: uuid.UUID,
    pagination: PaginationDep,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _authorize_unit(db, request, unit_id)
    svc = StrategyUnitKnowledgeLinkService(db)
    items, total = await svc.list(unit_id, **pagination)
    return PaginatedResponse(items=items, total=total, **pagination)


@router.delete("/knowledge-links/{link_id}", status_code=204)
async def delete_knowledge_link(
    unit_id: uuid.UUID,
    link_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _authorize_unit(db, request, unit_id)
    svc = StrategyUnitKnowledgeLinkService(db)
    await svc.delete(unit_id, link_id)


# ── Asset Links ──────────────────────────────────────────────────


@router.post("/asset-links", response_model=AssetLinkResponse, status_code=201)
async def create_asset_link(
    unit_id: uuid.UUID,
    data: AssetLinkCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _authorize_unit(db, request, unit_id)
    svc = StrategyUnitAssetLinkService(db)
    return await svc.create(unit_id, data)


@router.get("/asset-links", response_model=PaginatedResponse[AssetLinkResponse])
async def list_asset_links(
    unit_id: uuid.UUID,
    pagination: PaginationDep,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _authorize_unit(db, request, unit_id)
    svc = StrategyUnitAssetLinkService(db)
    items, total = await svc.list(unit_id, **pagination)
    return PaginatedResponse(items=items, total=total, **pagination)


@router.delete("/asset-links/{link_id}", status_code=204)
async def delete_asset_link(
    unit_id: uuid.UUID,
    link_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _authorize_unit(db, request, unit_id)
    svc = StrategyUnitAssetLinkService(db)
    await svc.delete(unit_id, link_id)
