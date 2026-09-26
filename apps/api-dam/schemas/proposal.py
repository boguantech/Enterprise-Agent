import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class ProposalResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    summary: str
    status: str
    source_domain: str
    has_attachment: bool
    original_filename: str
    file_size: int
    created_by: uuid.UUID
    review_comment: str
    reject_reason: str
    reviewer_id: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ProposalCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    summary: str = Field(default="")


class ProposalPatchRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    summary: str | None = Field(default=None)


class ProposalDownloadResponse(BaseModel):
    url: str
