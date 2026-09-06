import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class PublishingJob(BaseModel):
    """Review + approval + optional dispatch flow for a saved creation."""

    __tablename__ = "publishing_jobs"

    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    creation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    review_channel_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    dispatch_channel_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    source_platform_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    payload_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", index=True)
    approval_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    dispatch_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_requested", index=True)
    retry_count_review: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    retry_count_dispatch: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    remote_refs: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    last_error: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    review_delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatch_delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    feishu_approval_instance_code: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)

    # Compat fields kept for old API responses / migration window.
    channel_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    status: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    qq_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_log: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
