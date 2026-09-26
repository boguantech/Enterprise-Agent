"""Add DAM contract projections, local proposals and transport receipts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    for column in (
        sa.Column("snapshot_schema_version", sa.String(80), nullable=False, server_default=""),
        sa.Column("snapshot_json", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("attachment_refs", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source_service_id", sa.String(80), nullable=False, server_default="dam"),
        sa.Column("origin_actor_id", UUID, nullable=True),
        sa.Column("origin_actor_role_snapshot", sa.String(120), nullable=False, server_default=""),
        sa.Column("correlation_id", UUID, nullable=True),
        sa.Column("task_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("resource_version", sa.Integer, nullable=False, server_default="1"),
    ):
        op.add_column("review_tasks", column, schema="dam")
    op.alter_column("review_tasks", "created_by", existing_type=UUID, nullable=True, schema="dam")
    op.create_index("ix_review_tasks_correlation_id", "review_tasks", ["correlation_id"], schema="dam")
    # Existing rows may share an empty/default hash.  The unique index is
    # deliberately partial until a dry-run/backfill proves all historical
    # rows have a source identity and non-empty immutable hash.
    op.create_index(
        "ix_review_tasks_source_submission_hash",
        "review_tasks",
        ["workspace_id", "source_submission_id", "snapshot_hash"],
        unique=True,
        postgresql_where=sa.text("source_submission_id IS NOT NULL AND snapshot_hash <> ''"),
        schema="dam",
    )

    for column in (
        sa.Column("checksum", sa.String(160), nullable=False, server_default=""),
        sa.Column("etag", sa.String(512), nullable=False, server_default=""),
        sa.Column("resource_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("availability", sa.String(20), nullable=False, server_default="available"),
    ):
        op.add_column("media_files", column, schema="dam")
    op.create_index("ix_media_files_availability", "media_files", ["availability"], schema="dam")

    for column in (
        sa.Column("source_domain", sa.String(20), nullable=False, server_default="dam"),
        sa.Column("source_script_submission_id", UUID, nullable=True),
        sa.Column("source_script_snapshot_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("review_task_id", UUID, nullable=True),
        sa.Column("checksum", sa.String(160), nullable=False, server_default=""),
        sa.Column("etag", sa.String(512), nullable=False, server_default=""),
        sa.Column("resource_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("availability", sa.String(20), nullable=False, server_default="available"),
    ):
        op.add_column("finished_videos", column, schema="dam")
    op.create_index("ix_finished_videos_availability", "finished_videos", ["availability"], schema="dam")
    op.create_index(
        "ix_finished_videos_source_script_submission_id",
        "finished_videos",
        ["source_script_submission_id"],
        schema="dam",
    )

    op.add_column(
        "media_script_relations",
        sa.Column("source_domain", sa.String(20), nullable=False, server_default="content"),
        schema="dam",
    )
    op.add_column("media_script_relations", sa.Column("source_id", UUID, nullable=True), schema="dam")
    op.execute("UPDATE dam.media_script_relations SET source_id = content_publishing_job_id WHERE source_id IS NULL")
    op.alter_column("media_script_relations", "source_id", existing_type=UUID, nullable=False, schema="dam")
    op.create_index("ix_media_script_relations_source_id", "media_script_relations", ["source_id"], schema="dam")

    op.create_table(
        "dam_proposals",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending_review"),
        sa.Column("scheme_storage_key", sa.String(500), nullable=False, server_default=""),
        sa.Column("scheme_filename", sa.String(255), nullable=False, server_default=""),
        sa.Column("scheme_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("created_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_dam_proposals_workspace_id", "dam_proposals", ["workspace_id"], schema="dam")
    op.create_index("ix_dam_proposals_status", "dam_proposals", ["status"], schema="dam")

    op.create_table(
        "integration_outbox",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("event_id", UUID, nullable=False, unique=True),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("aggregate_type", sa.String(80), nullable=False),
        sa.Column("aggregate_id", UUID, nullable=False),
        sa.Column("aggregate_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("payload_json", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(120), nullable=False, server_default=""),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_integration_outbox_status", "integration_outbox", ["status"], schema="dam")
    op.create_index("ix_integration_outbox_workspace_id", "integration_outbox", ["workspace_id"], schema="dam")

    op.create_table(
        "request_receipts",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("service_id", sa.String(80), nullable=False),
        sa.Column("key_id", sa.String(120), nullable=False),
        sa.Column("nonce", UUID, nullable=False),
        sa.Column("idempotency_key", sa.String(160), nullable=False, server_default=""),
        sa.Column("workspace_id", UUID, nullable=True),
        sa.Column("body_hash", sa.String(64), nullable=False),
        sa.Column("response_status", sa.Integer, nullable=True),
        sa.Column("safe_response_json", JSONB, nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("service_id", "nonce", name="uq_request_receipt_service_nonce"),
        sa.UniqueConstraint("service_id", "idempotency_key", name="uq_request_receipt_service_idempotency"),
        schema="dam",
    )
    op.create_index("ix_request_receipts_service_id", "request_receipts", ["service_id"], schema="dam")


def downgrade() -> None:
    op.drop_index("ix_request_receipts_service_id", table_name="request_receipts", schema="dam")
    op.drop_table("request_receipts", schema="dam")
    op.drop_index("ix_integration_outbox_workspace_id", table_name="integration_outbox", schema="dam")
    op.drop_index("ix_integration_outbox_status", table_name="integration_outbox", schema="dam")
    op.drop_table("integration_outbox", schema="dam")
    op.drop_index("ix_dam_proposals_status", table_name="dam_proposals", schema="dam")
    op.drop_index("ix_dam_proposals_workspace_id", table_name="dam_proposals", schema="dam")
    op.drop_table("dam_proposals", schema="dam")
    op.drop_index("ix_media_script_relations_source_id", table_name="media_script_relations", schema="dam")
    op.drop_column("media_script_relations", "source_id", schema="dam")
    op.drop_column("media_script_relations", "source_domain", schema="dam")
    op.drop_index("ix_finished_videos_source_script_submission_id", table_name="finished_videos", schema="dam")
    op.drop_index("ix_finished_videos_availability", table_name="finished_videos", schema="dam")
    for column in ("availability", "resource_version", "etag", "checksum", "review_task_id", "source_script_snapshot_hash", "source_script_submission_id", "source_domain"):
        op.drop_column("finished_videos", column, schema="dam")
    op.drop_index("ix_media_files_availability", table_name="media_files", schema="dam")
    for column in ("availability", "resource_version", "etag", "checksum"):
        op.drop_column("media_files", column, schema="dam")
    op.drop_index("ix_review_tasks_source_submission_hash", table_name="review_tasks", schema="dam")
    op.drop_index("ix_review_tasks_correlation_id", table_name="review_tasks", schema="dam")
    for column in ("resource_version", "task_version", "correlation_id", "origin_actor_role_snapshot", "origin_actor_id", "source_service_id", "attachment_refs", "snapshot_json", "snapshot_schema_version"):
        op.drop_column("review_tasks", column, schema="dam")
