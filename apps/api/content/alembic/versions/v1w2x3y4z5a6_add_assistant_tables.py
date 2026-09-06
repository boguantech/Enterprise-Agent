"""Add assistant conversation and memory tables.

Revision ID: v1w2x3y4z5a6
Revises: u0v1w2x3y4z5
Create Date: 2026-05-21
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "v1w2x3y4z5a6"
down_revision = "u0v1w2x3y4z5"
branch_labels = None
depends_on = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "assistant_threads",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("merchant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("focus_offer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("offers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(255), nullable=False, server_default="新对话"),
        sa.Column("role_id", sa.String(64), nullable=False, server_default="professional_advisor"),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("channel", sa.String(32), nullable=False, server_default="webui"),
        sa.Column("context_summary", sa.Text(), nullable=True),
        sa.Column("context_window_tokens", sa.Integer(), nullable=False, server_default=sa.text("200000")),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_message_preview", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_assistant_threads_merchant_id", "assistant_threads", ["merchant_id"])
    op.create_index("ix_assistant_threads_focus_offer_id", "assistant_threads", ["focus_offer_id"])
    op.create_index("ix_assistant_threads_role_id", "assistant_threads", ["role_id"])
    op.create_index("ix_assistant_threads_status", "assistant_threads", ["status"])
    op.create_index("ix_assistant_threads_created_by_user_id", "assistant_threads", ["created_by_user_id"])

    op.create_table(
        "assistant_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("merchant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("assistant_threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_assistant_messages_merchant_id", "assistant_messages", ["merchant_id"])
    op.create_index("ix_assistant_messages_thread_id", "assistant_messages", ["thread_id"])
    op.create_index("ix_assistant_messages_sequence", "assistant_messages", ["sequence"])

    op.create_table(
        "assistant_memories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("merchant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="candidate"),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("source", sa.String(32), nullable=False, server_default="assistant"),
        sa.Column("source_thread_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("assistant_threads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_message_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("assistant_messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("accepted_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("rejected_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_assistant_memories_merchant_id", "assistant_memories", ["merchant_id"])
    op.create_index("ix_assistant_memories_status", "assistant_memories", ["status"])
    op.create_index("ix_assistant_memories_source_thread_id", "assistant_memories", ["source_thread_id"])
    op.create_index("ix_assistant_memories_source_message_id", "assistant_memories", ["source_message_id"])
    op.create_index("ix_assistant_memories_created_by_user_id", "assistant_memories", ["created_by_user_id"])


def downgrade() -> None:
    op.drop_index("ix_assistant_memories_created_by_user_id", table_name="assistant_memories")
    op.drop_index("ix_assistant_memories_source_message_id", table_name="assistant_memories")
    op.drop_index("ix_assistant_memories_source_thread_id", table_name="assistant_memories")
    op.drop_index("ix_assistant_memories_status", table_name="assistant_memories")
    op.drop_index("ix_assistant_memories_merchant_id", table_name="assistant_memories")
    op.drop_table("assistant_memories")

    op.drop_index("ix_assistant_messages_sequence", table_name="assistant_messages")
    op.drop_index("ix_assistant_messages_thread_id", table_name="assistant_messages")
    op.drop_index("ix_assistant_messages_merchant_id", table_name="assistant_messages")
    op.drop_table("assistant_messages")

    op.drop_index("ix_assistant_threads_created_by_user_id", table_name="assistant_threads")
    op.drop_index("ix_assistant_threads_status", table_name="assistant_threads")
    op.drop_index("ix_assistant_threads_role_id", table_name="assistant_threads")
    op.drop_index("ix_assistant_threads_focus_offer_id", table_name="assistant_threads")
    op.drop_index("ix_assistant_threads_merchant_id", table_name="assistant_threads")
    op.drop_table("assistant_threads")
