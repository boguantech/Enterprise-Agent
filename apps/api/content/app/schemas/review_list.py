import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ReviewBatchCreateRequest(BaseModel):
    creation_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=50)


class ReviewBatchItemResponse(BaseModel):
    creation_id: uuid.UUID
    title: str
    roi_p50: float | None = None
    platform_id: str | None = None


class ReviewBatchCreateResponse(BaseModel):
    review_batch_id: uuid.UUID
    item_count: int
    items: list[ReviewBatchItemResponse]


class ReviewChannelOption(BaseModel):
    id: uuid.UUID
    name: str
    adapter_type: str


class ReviewListItemResponse(BaseModel):
    creation_id: uuid.UUID
    title: str
    roi_p50: float | None = None
    platform_id: str | None = None
    prediction_status: str | None = None
    kol_profile_id: uuid.UUID | None = None
    kol_display_name: str | None = None


class ReviewListResponse(BaseModel):
    review_batch_id: uuid.UUID
    workspace_id: uuid.UUID
    items: list[ReviewListItemResponse]
    review_channels: list[ReviewChannelOption]


class ReviewListSubmitItem(BaseModel):
    creation_id: uuid.UUID
    kol_profile_id: uuid.UUID | None = None


class ReviewListSubmitRequest(BaseModel):
    items: list[ReviewListSubmitItem] = Field(..., min_length=1, max_length=50)


class ReviewSubmissionJobResponse(BaseModel):
    publishing_job_id: uuid.UUID
    creation_id: uuid.UUID
    review_channel_id: uuid.UUID | None = None
    review_status: str
    approval_status: str
    dispatch_status: str
    created_at: datetime


class ReviewListSubmitResponse(BaseModel):
    review_batch_id: uuid.UUID
    created_count: int
    jobs: list[ReviewSubmissionJobResponse]
