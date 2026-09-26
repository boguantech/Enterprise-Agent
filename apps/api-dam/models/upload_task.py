import uuid
from datetime import datetime
from sqlalchemy import String, BigInteger, Text, JSON, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from models.base import UUIDBase


class UploadTask(UUIDBase):
    """
    上传任务聚合根。保障 OSS 对象与数据库记录一致性。
    旧: files.UploadTask (int PK, project FK, oss_key)
    新: dam.upload_tasks (UUID PK, workspace_id UUID, storage_key)

    状态机: pending → ready | failed | orphaned | deleted
    仅由前端 confirm 推进到 ready；对象存储 callback 不属于运行时合同。
    """
    __tablename__ = "upload_tasks"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id"), nullable=False, index=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.users.id"), nullable=False, index=True
    )

    # pending / ready / failed / orphaned / deleted
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )

    # 资源类型: media(素材) / script(脚本) / scheme(审核方案) / finished_video(成片)
    resource_type: Mapped[str] = mapped_column(String(20), nullable=False, default="media")

    # 旧: oss_key → 新: storage_key
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    content_type: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    expected_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    actual_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    etag: Mapped[str] = mapped_column(String(128), nullable=False, default="")

    # 前端在创建任务时填写的业务元数据，ready 后原样写入 MediaFile
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    folder_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    relative_path: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="")

    # 落库前缓存关联 ID（MediaFile 尚未创建）
    script_ids_cache: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    tag_option_ids_cache: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    expire_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ai_tag_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_requested")
    ai_tag_attempts: Mapped[int] = mapped_column(nullable=False, default=0)
    ai_tag_error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lease_token: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    # ready 后关联正式素材/脚本/方案（幂等保证：不重复创建）
    media_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.media_files.id", use_alter=True), nullable=True
    )
    script_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.scripts.id", use_alter=True), nullable=True
    )
    review_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.review_tasks.id", use_alter=True), nullable=True
    )


class FolderDownloadTask(UUIDBase):
    """
    文件夹异步打包下载任务。
    旧: files.FolderDownloadTask (int PK)
    新: dam.folder_download_tasks (UUID PK, workspace_id)

    状态机: pending → running → done | failed → expired
    """
    __tablename__ = "folder_download_tasks"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id"), nullable=False, index=True
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.users.id"), nullable=False
    )
    folder_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # pending / running / done / failed / expired
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )
    total_files: Mapped[int] = mapped_column(nullable=False, default=0)
    total_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    zip_storage_key: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    zip_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_token: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
