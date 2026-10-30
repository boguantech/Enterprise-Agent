import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class FinishedVideoResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    description: str
    storage_key: str
    original_filename: str
    mime_type: str
    file_size: int
    script_id: uuid.UUID | None
    uploaded_by: uuid.UUID
    review_status: str
    reject_reason: str
    review_comment: str
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    # 预览 / 下载相关
    video_url: str | None = None
    thumbnail_url: str | None = None
    created_at: datetime
    updated_at: datetime
    source_domain: str = "dam"
    source_script_submission_id: uuid.UUID | None = None
    source_script_snapshot_hash: str = ""
    review_task_id: uuid.UUID | None = None
    checksum: str = ""
    etag: str = ""
    resource_version: int = 1
    availability: str = "available"
    model_config = {"from_attributes": True}


class FinishedVideoListQuery(BaseModel):
    review_status: str | None = None
    uploader_id: uuid.UUID | None = None
    script_id: uuid.UUID | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class FinishedVideoPatchRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    script_id: uuid.UUID | None = None


class VideoReviewRequest(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    reject_reason: str = Field(default="", max_length=1000)
    review_comment: str = Field(default="", max_length=1000)


class VideoDownloadResponse(BaseModel):
    url: str
