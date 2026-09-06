"""Allow channel-free compatibility jobs in the legacy channel column.

Revision ID: dam2_nullable_compat_channel
Revises: dam1_nullable_review_channel
Create Date: 2026-07-15
"""

from alembic import op
from sqlalchemy.dialects import postgresql


revision = "dam2_nullable_compat_channel"
down_revision = "dam1_nullable_review_channel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "publishing_jobs",
        "channel_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )


def downgrade() -> None:
    op.execute("DELETE FROM publishing_jobs WHERE channel_id IS NULL")
    op.alter_column(
        "publishing_jobs",
        "channel_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
