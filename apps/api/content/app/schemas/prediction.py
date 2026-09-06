from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class PredictionProfile(str, Enum):
    LIGHTGBM_FAST = "lightgbm_fast"
    LIGHTGBM_PERSONA_ACCURACY = "lightgbm_persona_accuracy"


PREDICTION_PROFILE_DEFAULT = PredictionProfile.LIGHTGBM_FAST
PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE = "CONTENT_PREDICTION_PROFILE_UNSUPPORTED"
PREDICTION_PROVIDER_UNAVAILABLE_ERROR_CODE = "CONTENT_PREDICTION_PROVIDER_UNAVAILABLE"
APPROVED_PREDICTION_PROFILES = tuple(profile.value for profile in PredictionProfile)


class PersonaProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    persona_id: str
    source: Literal["llm"]
    provider: str
    model: str
    persona_card_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    will_click: bool
    purchase_intent_7d: float = Field(ge=0, le=1)


class PredictionResultProjection(BaseModel):
    """Public Creation projection for both completed and failed predictions.

    Legacy rows can lack provenance fields, so the fields remain optional while
    newly persisted LightGBM snapshots always populate them.  Extra prediction
    metrics stay forward-compatible and are still described as an object by
    OpenAPI instead of collapsing the entire contract to an untyped mapping.
    """

    model_config = ConfigDict(extra="allow")

    profile: PredictionProfile | None = None
    mode: Literal["lightgbm", "lightgbm_persona"] | None = None
    status: Literal["done", "completed", "failed", "error"] | None = None
    model_version: str | None = None
    feature_version: str | None = None
    input_snapshot_hash: str | None = None
    prediction_snapshot_id: uuid.UUID | None = None
    persona_source: str | None = None
    persona_provenance: list[dict[str, Any]] | None = None
    persona_failure_reason: str | None = None
    failure_source: str | None = None
    predicted_at: datetime | None = None
    roi_p35: float | None = None
    roi_p50: float | None = None
    roi_p65: float | None = None
    per_platform: dict[str, dict[str, Any]] | None = None


class PredictionSnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    creation_id: uuid.UUID
    profile: PredictionProfile
    mode: Literal["lightgbm", "lightgbm_persona"]
    platform: str
    status: Literal["completed", "failed"]
    model_version: str
    feature_version: str
    input_snapshot_hash: str
    prediction: dict[str, Any] | None = None
    persona_source: str | None = None
    persona_provenance: list[dict[str, Any]] | None = None
    persona_failure_reason: str | None = None
    failure_source: str | None = None
    created_at: datetime


class PublishingPredictionBindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    publishing_job_id: uuid.UUID
    platform: str
    prediction_snapshot_id: uuid.UUID
    created_at: datetime


class PredictionShadowGateResponse(BaseModel):
    qualified_items: int = Field(ge=0)
    observation_days: int = Field(ge=0)
    passed: bool
    threshold_items: int = 10_000
    threshold_days: int = 30
