import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class ScriptResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    content: str
    status: str
    source: str = "dam_local"
    storage_key: str
    original_filename: str
    file_size: int
    has_attachment: bool = False
    created_by: uuid.UUID
    review_comment: str = ""
    reject_reason: str = ""
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ScriptCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(default="")


class ScriptPatchRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None)
    status: str | None = Field(default=None, pattern="^(pending_review|approved|rejected|archived)$")


class ScriptDownloadResponse(BaseModel):
    url: str
