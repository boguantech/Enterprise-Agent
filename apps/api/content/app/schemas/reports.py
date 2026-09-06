import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PredictionVsActualItem(BaseModel):
    publishing_job_id: uuid.UUID
    creation_id: uuid.UUID
    script_title: str
    platform: str | None = None
    prediction_snapshot_id: uuid.UUID | None = None
    predicted_roi_p50: float | None = None
    predicted_roi_p35: float | None = None
    predicted_roi_p65: float | None = None
    predicted_roi_range: str | None = None
    direct_attribution_roi: float | None = None
    direct_attributed_net_revenue_cny: float | None = None
    actual_spend_cny: float | None = None
    conversion_estimate_revenue_cny: float | None = None
    conversion_estimate_roi: float | None = None
    revenue_attribution: Literal["direct_attribution", "conversion_estimate", "unavailable"] = "unavailable"
    actual_conversions: int | None = None
    engagement_rate: float | None = None
    engagement_metric_label_zh: str = "内容互动率"
    engagement_rate_semantic_zh: str | None = None
    unavailable_reason: str | None = None
    roi_eligible: bool = False
    deviation_ratio: float | None = None
    deviation_pct: float | None = None
    deviation_direction: str = "not_applicable"
    published_at: datetime
    status: str = "published"


class PredictionVsActualSummary(BaseModel):
    total_scripts: int = 0
    total_direct_attributed_net_revenue_cny: float = 0
    total_actual_spend_cny: float = 0
    total_conversion_estimate_revenue_cny: float = 0
    total_conversions: int = 0
    avg_direct_attribution_roi: float | None = None
    avg_predicted_roi: float | None = None
    avg_deviation_pct: float | None = None
    overestimated_count: int = 0
    underestimated_count: int = 0
    matched_count: int = 0


class PredictionVsActualReportResponse(BaseModel):
    workspace_id: uuid.UUID
    start_date: date
    end_date: date
    platform: str | None = None
    generated_at: datetime
    items: list[PredictionVsActualItem] = Field(default_factory=list)
    summary: PredictionVsActualSummary


class ContentMetricsDiagnosticResponse(BaseModel):
    snapshot_id: uuid.UUID
    workspace_id: uuid.UUID
    publishing_job_id: uuid.UUID
    prediction_snapshot_id: uuid.UUID
    platform: str
    content_type: str
    snapshot_at: datetime
    matures_at: datetime
    source: str
    currency: str
    timezone: str
    exchange_rate_to_cny: float
    attribution_window_days: int
    revenue_attribution: Literal["direct_attribution", "conversion_estimate", "unavailable"]
    content_engagement_rate: float | None = None
    engagement_rate_context: dict = Field(default_factory=dict)
    raw_platform_fields: dict[str, float | int] = Field(default_factory=dict)
