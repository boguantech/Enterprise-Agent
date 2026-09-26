import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import UUIDBase


class MediaScriptRelation(UUIDBase):
    """One Workspace-scoped relation to a DAM or Content script source."""

    __tablename__ = "media_script_relations"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "media_file_id",
            "source_domain",
            "source_id",
            name="uq_media_script_relation",
        ),
        {"schema": "dam"},
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.media_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_domain: Mapped[str] = mapped_column(String(20), nullable=False, default="content")
    source_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    content_publishing_job_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    observed_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dam.users.id"), nullable=True
    )

    media_file: Mapped["MediaFile"] = relationship(back_populates="script_relations")
