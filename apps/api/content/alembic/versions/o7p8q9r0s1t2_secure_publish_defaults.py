"""Secure publish adapter defaults

Revision ID: o7p8q9r0s1t2
Revises: n6p7q8r9s0t1
Create Date: 2026-05-12
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "o7p8q9r0s1t2"
down_revision = "n6p7q8r9s0t1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE publishing_channels SET channel_type = 'webhook' WHERE channel_type = 'onebot'")
    op.execute("UPDATE publishing_channels SET adapter_type = 'feishu_bot' WHERE adapter_type = 'onebot'")
    op.alter_column(
        "publishing_channels",
        "channel_type",
        existing_type=sa.String(length=32),
        server_default="webhook",
        existing_nullable=False,
    )
    op.alter_column(
        "publishing_channels",
        "adapter_type",
        existing_type=sa.String(length=32),
        server_default="feishu_bot",
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "publishing_channels",
        "adapter_type",
        existing_type=sa.String(length=32),
        server_default="onebot",
        existing_nullable=False,
    )
    op.alter_column(
        "publishing_channels",
        "channel_type",
        existing_type=sa.String(length=32),
        server_default="onebot",
        existing_nullable=False,
    )
