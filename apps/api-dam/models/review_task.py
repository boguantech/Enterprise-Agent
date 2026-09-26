import uuid
from datetime import datetime
from sqlalchemy import String, Text, ForeignKey, DateTime, BigInteger, JSON
from sqlalchemy.orm import Mapped, mapped_column
from models.base import UUIDBase


class ReviewTask(UUIDBase):
    """
    统一审核任务聚合根。新架构特有，旧项目中没有对应实体。
    承接来自 Content 的 proposal/script 审核请求，以及 DAM 成片审核记录。

    target_type: proposal / script / finished_video
    source_domain: content / dam
    状态机: pending_review → approved | rejected

    规则:
    - 同一 target_type + target_id 同时只能有一个活跃待审核任务
    - DAM 只维护审核记录和结论，不负责改变 Content 主对象状态
    - 审核完成后通过 content_gateway 回写结果
    """
    __tablename__ = "review_tasks"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id"), nullable=False, index=True
    )
    # proposal / script / finished_video
    target_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    source_submission_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    # content / dam
    source_domain: Mapped[str] = mapped_column(String(20), nullable=False, default="dam")

    # 展示用标题/摘要（由 Content 提交时传入）
    display_title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    display_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # pending_review / approved / rejected
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending_review", index=True
    )
    review_comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reject_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # 方案附件（OSS 存储）
    scheme_storage_key: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    scheme_filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    scheme_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.users.id"), nullable=True
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.users.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    snapshot_schema_version: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    attachment_refs: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    source_service_id: Mapped[str] = mapped_column(String(80), nullable=False, default="dam", server_default="dam")
    origin_actor_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    origin_actor_role_snapshot: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    task_version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    resource_version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")


class DamProposal(UUIDBase):
    """DAM-local Proposal business record; ReviewTask stores only review facts."""

    __tablename__ = "dam_proposals"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending_review", index=True)
    scheme_storage_key: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    scheme_filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    scheme_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("dam.users.id"), nullable=False, index=True)
