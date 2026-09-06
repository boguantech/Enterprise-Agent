"""Allow channel-free DAM compatibility approval jobs.

Revision ID: dam1_nullable_review_channel
Revises: pf1_platform_accounts
Create Date: 2026-07-15
"""

from alembic import op
from sqlalchemy.dialects import postgresql


revision = "dam1_nullable_review_channel"
down_revision = "pf1_platform_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "publishing_jobs",
        "review_channel_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )


def downgrade() -> None:
    op.execute("DELETE FROM publishing_jobs WHERE review_channel_id IS NULL")
    op.alter_column(
        "publishing_jobs",
        "review_channel_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
