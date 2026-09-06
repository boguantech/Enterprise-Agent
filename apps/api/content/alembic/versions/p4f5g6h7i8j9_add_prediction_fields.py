"""Add merchant test flag and creation review batch id.

Revision ID: p4f5g6h7i8j9
Revises: o7p8q9r0s1t2
Create Date: 2026-05-13
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "p4f5g6h7i8j9"
down_revision = "o7p8q9r0s1t2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "merchants",
        sa.Column("is_test", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "creations",
        sa.Column("review_batch_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_creations_review_batch_id", "creations", ["review_batch_id"])


def downgrade() -> None:
    op.drop_index("ix_creations_review_batch_id", table_name="creations")
    op.drop_column("creations", "review_batch_id")
    op.drop_column("merchants", "is_test")
