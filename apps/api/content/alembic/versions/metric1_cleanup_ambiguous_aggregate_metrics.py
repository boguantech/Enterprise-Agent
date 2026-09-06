"""Remove ambiguous aggregate metrics from the existing JSON ledger.

Revision ID: metric1_cleanup_aggregates
Revises: sec2_drop_guest_access
"""

from alembic import op


revision = "metric1_cleanup_aggregates"
down_revision = "sec2_drop_guest_access"
branch_labels = None
depends_on = "pred1_prediction_snapshots"


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION pg_temp.content_strip_ambiguous_metrics(value jsonb)
        RETURNS jsonb
        LANGUAGE sql
        IMMUTABLE
        STRICT
        AS $$
          SELECT CASE jsonb_typeof(value)
            WHEN 'object' THEN COALESCE(
              (
                SELECT jsonb_object_agg(key, pg_temp.content_strip_ambiguous_metrics(child))
                FROM jsonb_each(value) AS entry(key, child)
                WHERE key NOT IN ('interactions', 'total_interactions', 'actual_interactions')
              ),
              '{}'::jsonb
            )
            WHEN 'array' THEN COALESCE(
              (
                SELECT jsonb_agg(pg_temp.content_strip_ambiguous_metrics(child))
                FROM jsonb_array_elements(value) AS entry(child)
              ),
              '[]'::jsonb
            )
            ELSE value
          END
        $$
        """
    )
    op.execute(
        """
        UPDATE publishing_jobs
        SET remote_refs = pg_temp.content_strip_ambiguous_metrics(remote_refs)
        WHERE remote_refs IS NOT NULL
          AND (
            remote_refs::text LIKE '%"interactions"%'
            OR remote_refs::text LIKE '%"total_interactions"%'
            OR remote_refs::text LIKE '%"actual_interactions"%'
          )
        """
    )
    op.execute("DROP FUNCTION pg_temp.content_strip_ambiguous_metrics(jsonb)")


def downgrade() -> None:
    # The removed aggregates had no portable semantics. Recreating them would
    # fabricate data, so this cleanup is intentionally irreversible.
    pass
