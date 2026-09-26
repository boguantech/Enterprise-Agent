import uuid
from datetime import datetime
from sqlalchemy import String, BigInteger, Text, JSON, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from models.base import UUIDBase


class MediaFile(UUIDBase):
    """
    素材文件聚合根。
    旧: files.MediaFile (int PK, file=FileField, project FK)
    新: dam.media_files (UUID PK, storage_key=str, workspace_id UUID FK)
    """
    __tablename__ = "media_files"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    # OSS / MinIO 对象 key，对应旧 oss_key / file.name
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    # image / video / package / document / other
    file_type: Mapped[str] = mapped_column(String(20), nullable=False, default="other")
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    thumbnail_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    folder_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    relative_path: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.users.id"), nullable=False, index=True
    )
    upload_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.upload_tasks.id", use_alter=True), nullable=True
    )
    # 手工自定义标签 (非结构化)
    custom_tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    checksum: Mapped[str] = mapped_column(String(160), nullable=False, default="", server_default="")
    etag: Mapped[str] = mapped_column(String(512), nullable=False, default="", server_default="")
    resource_version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    availability: Mapped[str] = mapped_column(String(20), nullable=False, default="available", server_default="available", index=True)

    tags: Mapped[list["MediaTag"]] = relationship(
        back_populates="media_file", lazy="select", cascade="all, delete-orphan"
    )
    script_relations: Mapped[list["MediaScriptRelation"]] = relationship(
        back_populates="media_file", lazy="select", cascade="all, delete-orphan"
    )


class TagDimension(UUIDBase):
    """
    标签维度（地域维度、类型维度、内容维度等）。
    旧: tags.TagDimension (int PK, project FK)
    新: dam.tag_dimensions (UUID PK, workspace_id UUID FK, is_system 全局维度无 workspace)
    """
    __tablename__ = "tag_dimensions"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.workspaces.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    is_system: Mapped[bool] = mapped_column(nullable=False, default=False)
    ai_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    order: Mapped[int] = mapped_column(nullable=False, default=0)

    options: Mapped[list["TagOption"]] = relationship(
        back_populates="dimension", lazy="select", cascade="all, delete-orphan"
    )


class TagOption(UUIDBase):
    """
    标签选项。
    旧: tags.TagOption (int PK)
    新: dam.tag_options (UUID PK)
    """
    __tablename__ = "tag_options"
    __table_args__ = {"schema": "dam"}

    dimension_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.tag_dimensions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    value: Mapped[str] = mapped_column(String(50), nullable=False)
    ai_style_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    order: Mapped[int] = mapped_column(nullable=False, default=0)

    dimension: Mapped["TagDimension"] = relationship(back_populates="options")

    @property
    def dimension_name(self) -> str:
        return self.dimension.name if self.dimension else ""


class MediaTag(UUIDBase):
    """
    素材-标签关联（带来源）。
    旧: MediaFile.tag_options M2M (无来源字段)
    新: dam.media_tags (独立表，记录 source / confidence)
    """
    __tablename__ = "media_tags"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id"), nullable=False, index=True
    )
    media_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.media_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tag_option_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.tag_options.id"), nullable=True, index=True
    )
    # 非结构化标签文本（AI 自由打标时用）
    tag_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # manual / vision_llm / inherited_script / inherited_proposal
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.users.id"), nullable=True
    )

    media_file: Mapped["MediaFile"] = relationship(back_populates="tags")
    tag_option: Mapped["TagOption | None"] = relationship()
