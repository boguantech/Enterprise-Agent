import uuid

from typing import Any

from sqlalchemy import Boolean, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class PublishingChannel(BaseModel):
    """Generic outbound channel config for review and dispatch flows."""

    __tablename__ = "publishing_channels"

    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="review", index=True)
    adapter_type: Mapped[str] = mapped_column(String(32), nullable=False, default="feishu_bot", index=True)
    endpoint_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    routing_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    message_preset: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # Compat fields kept during the migration window. New code should
    # prefer endpoint_url/auth_config/routing_config.
    channel_type: Mapped[str] = mapped_column(String(32), nullable=False, default="webhook")
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    access_token: Mapped[str | None] = mapped_column(String(256), nullable=True)
    target_type: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "group" | "private"
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)     # Target recipient or room ID
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
