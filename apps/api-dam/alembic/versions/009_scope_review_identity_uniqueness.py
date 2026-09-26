"""Keep review identity uniqueness on source submissions only."""

from alembic import op
import sqlalchemy as sa


revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Finished videos may legitimately reference an already reviewed Content
    # script.  The duplicate-delivery guard belongs to the Content proposal /
    # script review identity, not to the separate finished-video review task.
    op.drop_index(
        "ix_review_tasks_source_submission_hash",
        table_name="review_tasks",
        schema="dam",
    )
    op.create_index(
        "ix_review_tasks_source_submission_hash",
        "review_tasks",
        ["workspace_id", "source_submission_id", "snapshot_hash"],
        unique=True,
        postgresql_where=sa.text(
            "source_submission_id IS NOT NULL "
            "AND snapshot_hash <> '' "
            "AND target_type IN ('proposal', 'script')"
        ),
        schema="dam",
    )
    op.execute(
        """
        UPDATE dam.review_tasks rt
        SET source_submission_id = fv.source_script_submission_id,
            snapshot_hash = fv.source_script_snapshot_hash,
            source_domain = fv.source_domain
        FROM dam.finished_videos fv
        WHERE fv.review_task_id = rt.id
          AND rt.target_type = 'finished_video'
          AND fv.source_script_submission_id IS NOT NULL
          AND length(fv.source_script_snapshot_hash) = 64
          AND (rt.source_submission_id IS NULL OR rt.snapshot_hash = '')
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_review_tasks_source_submission_hash",
        table_name="review_tasks",
        schema="dam",
    )
    op.create_index(
        "ix_review_tasks_source_submission_hash",
        "review_tasks",
        ["workspace_id", "source_submission_id", "snapshot_hash"],
        unique=True,
        postgresql_where=sa.text(
            "source_submission_id IS NOT NULL AND snapshot_hash <> ''"
        ),
        schema="dam",
    )
