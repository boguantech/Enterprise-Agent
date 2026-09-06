import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class User(BaseModel):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "NOT dam_binding_enabled OR "
            "(dam_actor_id IS NOT NULL AND dam_binding_verified_at IS NOT NULL)",
            name="ck_users_dam_binding_enabled_verified",
        ),
        CheckConstraint(
            "dam_binding_verified_at IS NULL OR dam_actor_id IS NOT NULL",
            name="ck_users_dam_binding_verified_actor",
        ),
        CheckConstraint(
            "content_role IN ('super_admin', 'workspace_admin', 'content_user')",
            name="ck_users_content_role",
        ),
        Index(
            "uq_users_dam_actor_id_not_null",
            "dam_actor_id",
            unique=True,
            postgresql_where=text("dam_actor_id IS NOT NULL"),
            sqlite_where=text("dam_actor_id IS NOT NULL"),
        ),
    )

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    content_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
        index=True,
    )
    content_role: Mapped[str] = mapped_column(
        String(32),
        default="content_user",
        server_default="content_user",
        nullable=False,
        index=True,
    )
    # Retained only as a database compatibility mirror while old migrations
    # and non-auth consumers are retired. Authorization must use
    # content_role/content_enabled via app.security_roles.
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    dam_actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    dam_binding_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )
    dam_binding_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    quota_policy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("account_quota_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
