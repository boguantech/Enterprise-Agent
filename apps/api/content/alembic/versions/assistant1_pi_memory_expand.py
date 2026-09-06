"""Expand the shared Memory and scoped MCP token contracts.

This migration is deliberately an expand-only step. Existing rows are marked
``legacy`` so the new runtime will never inject them until the explicit
cleanup command has been run.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "assistant1_pi_memory_expand"
down_revision = "metric1_cleanup_aggregates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("memory_entries", sa.Column("status", sa.String(16), nullable=False, server_default="legacy"))
    op.add_column("memory_entries", sa.Column("memory_type", sa.String(16), nullable=False, server_default="preference"))
    op.add_column("memory_entries", sa.Column("confidence", sa.Float(), nullable=True))
    op.add_column("memory_entries", sa.Column("source_thread_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("memory_entries", sa.Column("source_message_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("memory_entries", sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("memory_entries", sa.Column("accepted_by_user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("memory_entries", sa.Column("rejected_by_user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("memory_entries", sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("memory_entries", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("memory_entries", sa.Column("override_memory_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("memory_entries", sa.Column("conflict_json", postgresql.JSONB(), nullable=True))
    op.add_column("memory_entries", sa.Column("metadata_json", postgresql.JSONB(), nullable=True))
    op.create_index("ix_memory_entries_status", "memory_entries", ["status"])
    op.create_index("ix_memory_entries_source_thread_id", "memory_entries", ["source_thread_id"])
    op.create_index("ix_memory_entries_source_message_id", "memory_entries", ["source_message_id"])

    op.add_column("mcp_tokens", sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("mcp_tokens", sa.Column("tool_profiles_json", postgresql.JSONB(), nullable=True))
    op.add_column("mcp_tokens", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("mcp_tokens", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("mcp_tokens", sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_mcp_tokens_workspace_id", "mcp_tokens", ["workspace_id"])


def downgrade() -> None:
    op.drop_index("ix_mcp_tokens_workspace_id", table_name="mcp_tokens")
    for name in ("created_by_user_id", "expires_at", "is_active", "tool_profiles_json", "workspace_id"):
        op.drop_column("mcp_tokens", name)
    for name in ("ix_memory_entries_source_message_id", "ix_memory_entries_source_thread_id", "ix_memory_entries_status"):
        op.drop_index(name, table_name="memory_entries")
    for name in ("metadata_json", "conflict_json", "override_memory_id", "rejected_at", "accepted_at", "rejected_by_user_id", "accepted_by_user_id", "created_by_user_id", "source_message_id", "source_thread_id", "confidence", "memory_type", "status"):
        op.drop_column("memory_entries", name)
