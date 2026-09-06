import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.domain.enums import MarketingObjective, OfferCategory, OfferModel, OfferType
from app.schemas.knowledge import KnowledgeItemCreate, KnowledgeItemResponse


class OfferCreate(BaseModel):
    workspace_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    offer_type: OfferType = OfferType.PRODUCT
    offer_model: OfferModel | None = None
    description: str | None = None
    positioning: str | None = None
    target_audience_json: dict[str, Any] | None = None
    target_scenarios_json: dict[str, Any] | None = None
    core_selling_points_json: dict[str, Any] | None = None
    objections_json: dict[str, Any] | None = None
    proofs_json: dict[str, Any] | None = None
    pricing_info_json: dict[str, Any] | None = None
    category: OfferCategory | None = None
    locale: str = "zh-CN"
    primary_objective: MarketingObjective | None = None
    secondary_objectives_json: dict[str, Any] | None = None
    conv_value_cny: float | None = Field(None, ge=0)
    platform_budget_json: dict[str, Any] | None = None
    learning_rate_gamma: float | None = Field(None, ge=0, le=1)
    platform_target_roi_json: dict[str, Any] | None = None


class OfferUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    offer_type: OfferType | None = None
    offer_model: OfferModel | None = None
    description: str | None = None
    positioning: str | None = None
    target_audience_json: dict[str, Any] | None = None
    target_scenarios_json: dict[str, Any] | None = None
    core_selling_points_json: dict[str, Any] | None = None
    objections_json: dict[str, Any] | None = None
    proofs_json: dict[str, Any] | None = None
    pricing_info_json: dict[str, Any] | None = None
    category: OfferCategory | None = None
    locale: str | None = None
    status: str | None = None
    primary_objective: MarketingObjective | None = None
    secondary_objectives_json: dict[str, Any] | None = None
    conv_value_cny: float | None = Field(None, ge=0)
    platform_budget_json: dict[str, Any] | None = None
    learning_rate_gamma: float | None = Field(None, ge=0, le=1)
    platform_target_roi_json: dict[str, Any] | None = None


class OfferResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    offer_type: str
    offer_model: str | None = None
    description: str | None = None
    positioning: str | None = None
    target_audience_json: dict[str, Any] | None = None
    target_scenarios_json: dict[str, Any] | None = None
    core_selling_points_json: dict[str, Any] | None = None
    objections_json: dict[str, Any] | None = None
    proofs_json: dict[str, Any] | None = None
    pricing_info_json: dict[str, Any] | None = None
    category: str | None = None
    locale: str
    status: str
    primary_objective: str | None = None
    secondary_objectives_json: dict[str, Any] | None = None
    conv_value_cny: float | None = None
    platform_budget_json: dict[str, Any] | None = None
    learning_rate_gamma: float | None = None
    platform_target_roi_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OfferWithKnowledgeCreate(BaseModel):
    command_id: uuid.UUID
    offer: OfferCreate
    knowledge_items: list[KnowledgeItemCreate] = Field(..., min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_offer_scopes(self):
        for item in self.knowledge_items:
            if item.scope_type.value != "offer" or item.scope_id != self.command_id:
                raise ValueError("knowledge_items must use the command_id as their offer scope")
        return self


class OfferWithKnowledgeResponse(BaseModel):
    offer: OfferResponse
    knowledge_items: list[KnowledgeItemResponse]
    duplicate: bool = False
