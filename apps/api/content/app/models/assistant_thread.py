import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class AssistantThread(BaseModel):
    """Workspace-shared assistant conversation thread.

    Threads are shared inside a workspace workspace. `created_by_user_id` is
    audit metadata only, not an access boundary.
    """

    __tablename__ = "assistant_threads"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    focus_offer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("offers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="新对话")
    role_id: Mapped[str] = mapped_column(String(64), nullable=False, default="professional_advisor", index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="webui")
    context_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    context_window_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=200000)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_message_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
