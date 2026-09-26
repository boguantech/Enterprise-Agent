"""Persist immutable Content submission identity on DAM review tasks."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("review_tasks", sa.Column("source_submission_id", postgresql.UUID(as_uuid=True), nullable=True), schema="dam")
    op.add_column("review_tasks", sa.Column("snapshot_hash", sa.String(64), nullable=False, server_default=""), schema="dam")
    op.create_index("ix_review_tasks_source_submission_id", "review_tasks", ["source_submission_id"], schema="dam")


def downgrade() -> None:
    op.drop_index("ix_review_tasks_source_submission_id", table_name="review_tasks", schema="dam")
    op.drop_column("review_tasks", "snapshot_hash", schema="dam")
    op.drop_column("review_tasks", "source_submission_id", schema="dam")
