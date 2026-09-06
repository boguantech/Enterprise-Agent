"""Add Feishu approval instance code to publishing jobs

Revision ID: p4q5r6s7t8u9
Revises: p4f5g6h7i8j9
Create Date: 2026-05-14
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "p4q5r6s7t8u9"
down_revision = "p4f5g6h7i8j9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "publishing_jobs",
        sa.Column("feishu_approval_instance_code", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "ix_publishing_jobs_feishu_approval_instance_code",
        "publishing_jobs",
        ["feishu_approval_instance_code"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_publishing_jobs_feishu_approval_instance_code",
        table_name="publishing_jobs",
    )
    op.drop_column("publishing_jobs", "feishu_approval_instance_code")
