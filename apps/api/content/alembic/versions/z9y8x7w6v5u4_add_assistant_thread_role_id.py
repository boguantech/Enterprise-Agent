"""Add missing role_id column to assistant_threads.

Revision ID: z9y8x7w6v5u4
Revises: v1w2x3y4z5a6
Create Date: 2026-05-23
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "z9y8x7w6v5u4"
down_revision = "v1w2x3y4z5a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("assistant_threads")}
    if "role_id" not in columns:
        op.add_column(
            "assistant_threads",
            sa.Column(
                "role_id",
                sa.String(length=64),
                nullable=False,
                server_default="professional_advisor",
            ),
        )
    indexes = {index["name"] for index in inspector.get_indexes("assistant_threads")}
    if "ix_assistant_threads_role_id" not in indexes:
        op.create_index("ix_assistant_threads_role_id", "assistant_threads", ["role_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    indexes = {index["name"] for index in inspector.get_indexes("assistant_threads")}
    if "ix_assistant_threads_role_id" in indexes:
        op.drop_index("ix_assistant_threads_role_id", table_name="assistant_threads")
    columns = {column["name"] for column in inspector.get_columns("assistant_threads")}
    if "role_id" in columns:
        op.drop_column("assistant_threads", "role_id")
