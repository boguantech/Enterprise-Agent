from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class StrategySimulationReviewCreate(BaseModel):
    creation_id: uuid.UUID
    refresh: bool = False


class StrategySimulationReviewResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    offer_id: uuid.UUID | None = None
    creation_id: uuid.UUID
    platform: str | None = None
    status: str
    verdict: str | None = None
    verdict_reason: str | None = None
    risk_level: str | None = None
    raw_score: float | None = None
    adjusted_score: float | None = None
    oransim_request: dict[str, Any] | None = None
    oransim_response: dict[str, Any] | None = None
    per_platform_roi: dict[str, Any] | None = None
    review_summary: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RankedCreationResponse(BaseModel):
    creation_id: uuid.UUID
    workspace_id: uuid.UUID
    offer_id: uuid.UUID | None = None
    title: str
    platform: str | None = None
    raw_score: float | None = None
    adjusted_score: float | None = None
    platform_multiplier: float = 1.0
    platform_sample_count: int = 0
    platform_learning_active: bool = False
    rank_reason: str


class StrategyLearningStatusResponse(BaseModel):
    workspace_id: uuid.UUID
    offer_id: uuid.UUID
    platform: str | None = None
    sample_count: int = 0
    threshold: int = 20
    learning_active: bool = False
    platform_multipliers: dict[str, float] = {}
    platform_roi_deltas: dict[str, float] = {}
    platform_sample_counts: dict[str, int] = {}
    platform_sample_count: int = 0
    platform_learning_active: bool = False
    platform_multiplier: float = 1.0
    last_metrics_at: datetime | None = None
    computed_at: datetime | None = None
