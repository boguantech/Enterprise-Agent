from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, JSON, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class ProviderWorkspaceAuthorization(BaseModel):
    """Transitional, explicit authorization of a Provider config by a Workspace.

    provider_config_id is polymorphic because LLMConfig and
    MediaProviderConfig are intentionally kept as separate domain models.
    The service layer validates that the referenced row exists and matches
    provider_kind before a call is allowed.
    """

    __tablename__ = "provider_workspace_authorizations"
    __table_args__ = (
        UniqueConstraint(
            "provider_kind",
            "provider_config_id",
            "workspace_id",
            name="uq_provider_workspace_authorization",
        ),
        Index(
            "ix_provider_workspace_authorizations_lookup",
            "provider_kind",
            "provider_config_id",
            "workspace_id",
            "is_active",
        ),
    )

    provider_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    provider_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    capability_scope: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(String(600), nullable=True)
