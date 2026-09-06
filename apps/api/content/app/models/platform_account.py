import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class PlatformAccount(BaseModel):
    """Workspace-owned public platform account credentials and permissions."""

    __tablename__ = "platform_accounts"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "platform",
            "account_name",
            name="uq_platform_accounts_workspace_platform_name",
        ),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_name: Mapped[str] = mapped_column(String(128), nullable=False)
    remote_account_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    auth_type: Mapped[str] = mapped_column(String(32), nullable=False, default="browser_profile")
    credentials: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    credential_meta: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    permissions_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
