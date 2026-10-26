"""
上传任务 Pydantic schemas。
旧: files/serializers.py UploadTaskCreateSerializer / UploadTaskSerializer
新: Pydantic v2，字段名与新 API 草稿对齐（storage_key 替代 oss_key）。

校验规则直接移植旧项目 normalize_folder_name / normalize_relative_upload_path。
"""
import uuid
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator
from config import MAX_UPLOAD_BYTES


# ── 路径校验纯函数（移植自旧 files/serializers.py）────────────────────────────

def normalize_folder_name(value: str) -> str:
    """Normalize a folder path.

    ``/`` is the hierarchy separator (``list_folders`` already builds the tree
    from it); backslashes, absolute paths and ``..`` remain rejected so a
    browser folder upload cannot escape its Workspace prefix.
    """
    value = str(value or "").strip()
    if not value:
        return ""
    if "\\" in value:
        raise ValueError("folder_name 不能包含反斜杠")
    parts = []
    for part in value.split("/"):
        part = part.strip()
        if not part or part == ".":
            continue
        if part == "..":
            raise ValueError("folder_name 非法")
        parts.append(part)
    return "/".join(parts)


def normalize_relative_upload_path(value: str) -> str:
    value = str(value or "").strip().replace("\\", "/")
    if not value:
        return ""
    if value.startswith("/"):
        raise ValueError("relative_path 必须是相对路径")
    if len(value) >= 3 and value[1:3] == ":/":
        raise ValueError("relative_path 必须是相对路径")
    parts = []
    for part in value.split("/"):
        part = part.strip()
        if not part or part == ".":
            continue
        if part == "..":
            raise ValueError("relative_path 不能包含 ..")
        parts.append(part)
    return "/".join(parts)


# ── Request schemas ───────────────────────────────────────────────────────────

class UploadTaskCreateRequest(BaseModel):
    """POST /api/v1/dam/upload-tasks 请求体。"""
    filename: str = Field(max_length=255)
    file_size: int = Field(default=0, ge=0, le=MAX_UPLOAD_BYTES)
    content_type: str = Field(default="", max_length=100)
    resource_type: str = Field(default="media", pattern="^(media|script|scheme|finished_video)$")  # 资源类型
    review_task_id: uuid.UUID | None = None
    title: str = Field(default="", max_length=255)
    note: str = Field(default="")
    folder_name: str = Field(default="", max_length=255)
    relative_path: str = Field(default="", max_length=500)
    city: str = Field(default="", max_length=100)
    # 关联脚本 ID 列表（软引用，UUID）
    script_ids: list[uuid.UUID] = Field(default_factory=list)
    # 结构化标签选项 ID 列表
    tag_option_ids: list[uuid.UUID] = Field(default_factory=list)
    actor_id: uuid.UUID | None = None

    @field_validator("folder_name")
    @classmethod
    def validate_folder_name(cls, v: str) -> str:
        return normalize_folder_name(v)

    @field_validator("relative_path")
    @classmethod
    def validate_relative_path(cls, v: str) -> str:
        return normalize_relative_upload_path(v)

    @model_validator(mode="after")
    def validate_path_combo(self) -> "UploadTaskCreateRequest":
        if not self.folder_name and self.relative_path:
            raise ValueError("散文件上传不能包含 relative_path")
        return self


class UploadTaskConfirmRequest(BaseModel):
    """POST /api/v1/dam/upload-tasks/{id}/confirm 请求体（无必填字段，幂等）。"""
    pass


# ── Response schemas ──────────────────────────────────────────────────────────

class UploadPolicy(BaseModel):
    """S3-compatible direct upload policy."""
    upload_url: str
    fields: dict[str, str]


class UploadTaskResponse(BaseModel):
    """上传任务详情（供前端轮询状态使用）。"""
    id: uuid.UUID
    status: str
    storage_key: str
    original_filename: str
    expected_size: int
    created_at: datetime
    expire_at: datetime | None
    relative_path: str
    media_file_id: uuid.UUID | None
    error_message: str

    model_config = {"from_attributes": True}


class UploadTaskCreateResponse(BaseModel):
    """创建上传任务的响应：任务基本信息 + OSS 直传策略。"""
    task_id: uuid.UUID
    status: str
    storage_key: str
    expire_at: datetime | None
    upload_url: str
    fields: dict[str, str]

    model_config = {"from_attributes": True}


class UploadTaskConfirmResponse(BaseModel):
    """confirm 接口响应。"""
    detail: str = "ok"
    resource_type: str = "media"
    resource_id: uuid.UUID | None = None
