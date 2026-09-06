import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class StrategySimulationReview(BaseModel):
    __tablename__ = "strategy_simulation_reviews"

    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    offer_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    creation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    platform: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    verdict: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    verdict_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    adjusted_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    oransim_request: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    oransim_response: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    per_platform_roi: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    review_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class StrategyLearningWeight(BaseModel):
    __tablename__ = "strategy_learning_weights"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "offer_id",
            name="uq_strategy_learning_weights_scope",
        ),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    platform_multipliers: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    platform_roi_deltas: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    platform_sample_counts: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    learning_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_metrics_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
