"""Add immutable prediction snapshots and publishing bindings.

Revision ID: pred1_prediction_snapshots
Revises: dam3_content_dam_foundation
Create Date: 2026-08-09
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "pred1_prediction_snapshots"
down_revision = "dam3_content_dam_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prediction_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("platform", sa.String(length=80), nullable=False),
        sa.Column("profile", sa.String(length=64), nullable=False),
        sa.Column("mode", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("model_version", sa.String(length=128), nullable=False),
        sa.Column("feature_version", sa.String(length=128), nullable=False),
        sa.Column("input_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("input_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("prediction", postgresql.JSONB(), nullable=True),
        sa.Column("persona_provenance", postgresql.JSONB(), nullable=True),
        sa.Column("persona_source", sa.String(length=64), nullable=True),
        sa.Column("persona_failure_reason", sa.Text(), nullable=True),
        sa.Column("failure_source", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["creation_id"], ["creations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("workspace_id", "creation_id", "platform", "profile", "status", "input_snapshot_hash", "failure_source"):
        op.create_index(f"ix_prediction_snapshots_{column}", "prediction_snapshots", [column])

    op.create_table(
        "publishing_prediction_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("publishing_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("platform", sa.String(length=80), nullable=False),
        sa.Column("prediction_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["prediction_snapshot_id"], ["prediction_snapshots.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["publishing_job_id"], ["publishing_jobs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "publishing_job_id",
            "platform",
            name="uq_publishing_prediction_snapshot_job_platform",
        ),
    )
    op.create_index(
        "ix_publishing_prediction_snapshots_publishing_job_id",
        "publishing_prediction_snapshots",
        ["publishing_job_id"],
    )
    op.create_index(
        "ix_publishing_prediction_snapshots_platform",
        "publishing_prediction_snapshots",
        ["platform"],
    )
    op.create_index(
        "ix_publishing_prediction_snapshots_prediction_snapshot_id",
        "publishing_prediction_snapshots",
        ["prediction_snapshot_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_publishing_prediction_snapshots_prediction_snapshot_id",
        table_name="publishing_prediction_snapshots",
    )
    op.drop_index(
        "ix_publishing_prediction_snapshots_platform",
        table_name="publishing_prediction_snapshots",
    )
    op.drop_index(
        "ix_publishing_prediction_snapshots_publishing_job_id",
        table_name="publishing_prediction_snapshots",
    )
    op.drop_table("publishing_prediction_snapshots")
    for column in reversed(("workspace_id", "creation_id", "platform", "profile", "status", "input_snapshot_hash", "failure_source")):
        op.drop_index(f"ix_prediction_snapshots_{column}", table_name="prediction_snapshots")
    op.drop_table("prediction_snapshots")

