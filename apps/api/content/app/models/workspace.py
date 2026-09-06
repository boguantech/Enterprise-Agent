import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.offer import Offer


class Workspace(BaseModel):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(
            "NOT dam_binding_enabled OR "
            "(dam_workspace_id IS NOT NULL AND dam_binding_verified_at IS NOT NULL)",
            name="ck_workspaces_dam_binding_enabled_verified",
        ),
        CheckConstraint(
            "dam_binding_verified_at IS NULL OR dam_workspace_id IS NOT NULL",
            name="ck_workspaces_dam_binding_verified_workspace",
        ),
        Index(
            "uq_workspaces_dam_workspace_id_not_null",
            "dam_workspace_id",
            unique=True,
            postgresql_where=text("dam_workspace_id IS NOT NULL"),
            sqlite_where=text("dam_workspace_id IS NOT NULL"),
        ),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    workspace_type: Mapped[str] = mapped_column(String(32), nullable=False, default="goods")
    default_locale: Mapped[str] = mapped_column(String(16), nullable=False, default="zh-CN")
    supported_locales: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    brand_profile_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    tone_profile_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    compliance_profile_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_test: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    dam_workspace_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    dam_binding_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    dam_binding_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    offers: Mapped[list["Offer"]] = relationship("Offer", back_populates="workspace", lazy="selectin")
