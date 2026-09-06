import uuid

from sqlalchemy import Boolean, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.kol_profile import KOLProfile  # noqa: F401


class WorkspaceKOLRelation(BaseModel):
    __tablename__ = "workspace_kol_relations"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "kol_profile_id",
            name="uq_workspace_kol_relations_workspace_profile",
        ),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kol_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kol_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="prospect")
    is_preferred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    fit_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    average_roi_p50: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    kol_profile = relationship("KOLProfile", lazy="joined")
