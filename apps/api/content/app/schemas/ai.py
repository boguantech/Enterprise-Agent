import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class InferredKnowledgeItem(BaseModel):
    knowledge_type: str
    title: str
    content_raw: str
    confidence: float = 0.0


class InferKnowledgeRequest(BaseModel):
    offer_id: uuid.UUID
    language: str = "zh-CN"
    user_hint: str | None = None


class InferKnowledgeResponse(BaseModel):
    offer_id: uuid.UUID
    offer_name: str
    suggestions: dict[str, list[InferredKnowledgeItem]]


class ExistingKnowledgeItem(BaseModel):
    knowledge_type: str
    title: str
    content_raw: str = ""


class InferOfferKnowledgeRequest(BaseModel):
    """Infer knowledge from offer info. Works for both creation and update."""
    name: str
    offer_type: str = "product"
    description: str = ""
    language: str = "zh-CN"
    existing_knowledge: list[ExistingKnowledgeItem] | None = None


class InferOfferKnowledgeResponse(BaseModel):
    offer_name: str
    description: str | None = None
    suggestions: dict[str, list[InferredKnowledgeItem]]


class ExtractTextResponse(BaseModel):
    text: str
    source: str  # "file" | "url"
    filename: str | None = None


class ScriptWriterBatchRequest(BaseModel):
    offer_id: uuid.UUID
    strategy_unit_id: uuid.UUID | None = None
    system_prompt: str = Field("", max_length=20000)
    topic: str = Field("", max_length=2000)
    goal: str = Field(
        "seeding",
        pattern="^(reach_growth|lead_generation|conversion|education|traffic_redirect|other|seeding|knowledge_sharing|brand_awareness)$",
    )
    tone: str | None = None
    word_count: int = Field(150, ge=50, le=5000)
    cta: str | None = None
    industry: str | None = None
    reference: str | None = Field(None, max_length=5000)
    extra_req: str | None = Field(None, max_length=2000)
    language: str | None = None
    config_id: str | None = None
    model_override: str | None = None
    external_context_text: str | None = Field(None, max_length=8000)
    external_context_url: str | None = None
    platform_id: str | None = None
    persona_id: str | None = None
    goal_id: str | None = None
    structure_id: str | None = None
    save_creation: bool = True
    source_app: str = "script_writer"
    topic_plan_id: uuid.UUID | None = None
    version_count: int = Field(1, ge=1, le=20)
    total_budget: float | None = Field(None, gt=0)
    duration_sec: float | None = Field(None, gt=0)
    visual_style: str | None = Field(None, max_length=64)
    music_mood: str | None = Field(None, max_length=64)
    has_celeb: bool | None = None
    category: str | None = Field(None, max_length=128)
    own_brand: str | None = Field(None, max_length=255)
    competitors: list[str] = Field(default_factory=list, max_length=10)
    kol_profile_id: uuid.UUID | None = None
    kol_niche: str | None = Field(None, max_length=64)
    target_niches: list[str] | None = None
    platform_alloc: dict[str, float] | None = None


class ScriptDirectionResponse(BaseModel):
    version_index: int
    hook_type: str
    hook_instruction: str
    selling_point_focus: str
    scenario_focus: str | None = None
    audience_focus: str | None = None
    prompt_soft_constraints: str


class ScriptWriterVersionResponse(BaseModel):
    creation_id: uuid.UUID
    version_index: int
    title: str
    script: str
    structured_content: dict[str, Any] | None = None
    creative_direction: ScriptDirectionResponse
    prediction_task_id: uuid.UUID | None = None


class ScriptWriterBatchResponse(BaseModel):
    batch_id: uuid.UUID
    offer_id: uuid.UUID
    version_count: int
    created_count: int
    creations: list[ScriptWriterVersionResponse]


class KOLProfileBase(BaseModel):
    platform: str = Field(..., min_length=1, max_length=32)
    handle: str = Field(..., min_length=1, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=255)
    niche: str = Field(..., min_length=1, max_length=64)
    follower_count: int | None = Field(None, ge=0)
    avg_views: int | None = Field(None, ge=0)
    engagement_rate: float | None = Field(None, ge=0)
    language: str = Field("zh-CN", max_length=16)
    region: str | None = Field(None, max_length=64)
    price_tier: str | None = Field(None, max_length=32)
    content_style_tags: list[str] | None = Field(default_factory=list)
    profile_url: str | None = Field(None, max_length=1024)
    notes: str | None = Field(None, max_length=2000)
    metadata_json: dict[str, Any] | None = None
    is_active: bool = True


class KOLProfileCreate(KOLProfileBase):
    pass


class KOLProfileUpdate(BaseModel):
    platform: str | None = Field(None, min_length=1, max_length=32)
    handle: str | None = Field(None, min_length=1, max_length=128)
    display_name: str | None = Field(None, min_length=1, max_length=255)
    niche: str | None = Field(None, min_length=1, max_length=64)
    follower_count: int | None = Field(None, ge=0)
    avg_views: int | None = Field(None, ge=0)
    engagement_rate: float | None = Field(None, ge=0)
    language: str | None = Field(None, max_length=16)
    region: str | None = Field(None, max_length=64)
    price_tier: str | None = Field(None, max_length=32)
    content_style_tags: list[str] | None = None
    profile_url: str | None = Field(None, max_length=1024)
    notes: str | None = Field(None, max_length=2000)
    metadata_json: dict[str, Any] | None = None
    is_active: bool | None = None


class KOLProfileResponse(KOLProfileBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkspaceKOLRelationBase(BaseModel):
    workspace_id: uuid.UUID
    kol_profile_id: uuid.UUID
    status: str = Field("prospect", pattern="^(prospect|active|paused|blocked)$")
    is_preferred: bool = False
    fit_score: float | None = Field(None, ge=0, le=1)
    average_roi_p50: float | None = None
    notes: str | None = Field(None, max_length=2000)
    metadata_json: dict[str, Any] | None = None


class WorkspaceKOLRelationCreate(WorkspaceKOLRelationBase):
    pass


class WorkspaceKOLRelationUpdate(BaseModel):
    status: str | None = Field(None, pattern="^(prospect|active|paused|blocked)$")
    is_preferred: bool | None = None
    fit_score: float | None = Field(None, ge=0, le=1)
    average_roi_p50: float | None = None
    notes: str | None = Field(None, max_length=2000)
    metadata_json: dict[str, Any] | None = None


class WorkspaceKOLRelationResponse(WorkspaceKOLRelationBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    kol_profile: KOLProfileResponse | None = None

    model_config = {"from_attributes": True}
