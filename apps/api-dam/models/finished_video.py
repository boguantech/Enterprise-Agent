import uuid
from datetime import datetime
from sqlalchemy import String, BigInteger, Text, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from models.base import UUIDBase


class FinishedVideo(UUIDBase):
    """
    成片聚合根。
    旧: finishedvideos.FinishedVideo (int PK, video_file=FileField, project FK)
    新: dam.finished_videos (UUID PK, storage_key, workspace_id UUID)

    审核状态: pending_review → approved | rejected
    规则:
    - 上传者只能修改自己未通过审核的成片
    - 已通过审核不能再修改
    - 驳回后可重提（重置为 pending_review）
    """
    __tablename__ = "finished_videos"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    # 关联已发布脚本（软引用，不跨域 FK）
    script_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.users.id"), nullable=False, index=True
    )

    # pending_review / approved / rejected
    review_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending_review", index=True
    )
    reject_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    review_comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.users.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source_domain: Mapped[str] = mapped_column(String(20), nullable=False, default="dam", server_default="dam")
    source_script_submission_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    source_script_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
    review_task_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    checksum: Mapped[str] = mapped_column(String(160), nullable=False, default="", server_default="")
    etag: Mapped[str] = mapped_column(String(512), nullable=False, default="", server_default="")
    resource_version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    availability: Mapped[str] = mapped_column(String(20), nullable=False, default="available", server_default="available", index=True)
