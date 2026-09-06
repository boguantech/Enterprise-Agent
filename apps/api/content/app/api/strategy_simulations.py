from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.account_context_service import ensure_creation_access, ensure_offer_access
from app.application.strategy_simulation_service import (
    StrategyLearningService,
    StrategySimulationReviewService,
)
from app.database import get_db
from app.schemas.strategy_simulation import (
    RankedCreationResponse,
    StrategyLearningStatusResponse,
    StrategySimulationReviewCreate,
    StrategySimulationReviewResponse,
)

router = APIRouter(prefix="/strategy-simulations", tags=["strategy-simulations"])


@router.post("/reviews", response_model=StrategySimulationReviewResponse, status_code=201)
async def create_strategy_simulation_review(
    data: StrategySimulationReviewCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, data.creation_id)
    review = await StrategySimulationReviewService(db).create_review(
        creation_id=data.creation_id,
        refresh=data.refresh,
    )
    await db.commit()
    await db.refresh(review)
    return review


@router.get("/reviews", response_model=list[StrategySimulationReviewResponse])
async def list_strategy_simulation_reviews(
    request: Request,
    creation_id: uuid.UUID = Query(...),
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    return await StrategySimulationReviewService(db).list_reviews_for_creation(creation_id)


@router.get("/reviews/{review_id}", response_model=StrategySimulationReviewResponse)
async def get_strategy_simulation_review(
    review_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    review = await StrategySimulationReviewService(db).get_review(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Strategy simulation review not found")
    await ensure_creation_access(db, request, review.creation_id)
    return review


@router.get("/ranked-creations", response_model=list[RankedCreationResponse])
async def ranked_creations(
    request: Request,
    offer_id: uuid.UUID = Query(...),
    platform: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    offer = await ensure_offer_access(db, request, offer_id)
    return await StrategyLearningService(db).ranked_creations(
        workspace_id=offer.workspace_id,
        offer_id=offer.id,
        platform=platform,
    )


@router.get("/learning-status", response_model=StrategyLearningStatusResponse)
async def learning_status(
    request: Request,
    offer_id: uuid.UUID = Query(...),
    platform: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    offer = await ensure_offer_access(db, request, offer_id)
    return await StrategyLearningService(db).learning_status(
        workspace_id=offer.workspace_id,
        offer_id=offer.id,
        platform=platform,
    )
