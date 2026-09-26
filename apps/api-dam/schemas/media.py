"""
素材文件 Pydantic schemas。
旧: files/serializers.py MediaFileSerializer
新: Pydantic v2，storage_key 替代 file，tag_options 改为 MediaTagBrief 列表。
"""
import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class TagOptionBrief(BaseModel):
    id: uuid.UUID
    value: str
    dimension_id: uuid.UUID
    dimension_name: str
    model_config = {"from_attributes": True}


class MediaTagBrief(BaseModel):
    id: uuid.UUID
    tag_option_id: uuid.UUID | None
    tag_text: str | None
    source: str
    confidence: float | None
    tag_option: TagOptionBrief | None = None
    model_config = {"from_attributes": True}


class MediaFileResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    original_filename: str
    storage_key: str
    file_type: str
    mime_type: str
    file_size: int
    file_size_display: str = ""
    thumbnail_key: str | None
    note: str
    folder_name: str
    relative_path: str
    uploaded_by: uuid.UUID
    upload_task_id: uuid.UUID | None
    custom_tags: list
    tags: list[MediaTagBrief] = []
    # 关联脚本列表（软引用，只返回 id，名称由前端从 Content API 拉取）
    script_ids: list[uuid.UUID] = []
    # 预签名预览 URL（每次请求临时生成，不存库）
    preview_url: str | None = None
    thumbnail_url: str | None = None
    created_at: datetime
    updated_at: datetime
    checksum: str = ""
    etag: str = ""
    resource_version: int = 1
    availability: str = "available"
    model_config = {"from_attributes": True}


class MediaFileListQuery(BaseModel):
    """GET /api/v1/dam/media 查询参数。"""
    type: str | None = None
    script_id: uuid.UUID | None = None
    uploader_id: uuid.UUID | None = None
    date_from: str | None = None
    date_to: str | None = None
    q: str | None = None
    folder_name: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class MediaFilePatchRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    note: str | None = None
    custom_tags: list | None = None


class MediaTagUpdateRequest(BaseModel):
    """PATCH /api/v1/dam/media/{id}/tags 请求体。"""
    tag_option_ids: list[uuid.UUID] = Field(default_factory=list)
    city: str = Field(default="", max_length=100)


class MediaScriptLinkRequest(BaseModel):
    """PATCH /api/v1/dam/media/{id}/scripts 请求体。"""
    script_submission_ids: list[uuid.UUID] = Field(default_factory=list)
    actor_id: uuid.UUID


class MediaScriptLinkResponse(BaseModel):
    media_file_id: uuid.UUID
    script_submission_ids: list[uuid.UUID]


class MediaBatchDownloadRequest(BaseModel):
    """批量下载请求；对象存储不可用时必须 fail-closed。"""
    media_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)


class FolderSummaryResponse(BaseModel):
    name: str
    total_files: int = Field(ge=0)
    total_size: int = Field(ge=0)


class TagOptionCreateRequest(BaseModel):
    value: str = Field(min_length=1, max_length=50)
    ai_style_prompt: str = Field(default="")
    order: int = 0


class TagOptionPatchRequest(BaseModel):
    value: str | None = Field(default=None, min_length=1, max_length=50)
    ai_style_prompt: str | None = None
    order: int | None = None


class TagDimensionCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    ai_prompt: str = Field(default="")
    order: int = 0
    options: list[TagOptionCreateRequest] = Field(default_factory=list, max_length=200)


class TagDimensionPatchRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    ai_prompt: str | None = None
    order: int | None = None


class MediaDownloadResponse(BaseModel):
    url: str


class FolderDownloadLinkResponse(BaseModel):
    mode: str  # sync | async
    url: str | None = None
    task_id: uuid.UUID | None = None
    status: str | None = None
    filename: str = ""
    total_files: int = 0
    total_size: int = 0
    expires_in: int | None = None


class FolderDownloadTaskResponse(BaseModel):
    id: uuid.UUID
    status: str
    folder_name: str
    total_files: int
    total_size: int
    filename: str = ""
    download_url: str | None = None
    expires_in: int | None = None
    error_message: str = ""
    created_at: datetime
    model_config = {"from_attributes": True}
