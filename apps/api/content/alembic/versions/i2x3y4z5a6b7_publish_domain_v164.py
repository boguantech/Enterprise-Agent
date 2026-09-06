"""Add durable task runs and refactor publishing domain

Revision ID: i2x3y4z5a6b7
Revises: h1w2x3y4z5a6
Create Date: 2026-05-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "i2x3y4z5a6b7"
down_revision = "h1w2x3y4z5a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "task_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_type", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(80), nullable=True),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("unique_key", sa.String(255), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("params", postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("attempts", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("max_attempts", sa.Integer, nullable=False, server_default=sa.text("3")),
        sa.Column("progress", sa.Integer, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("locked_by", sa.String(128), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_task_runs_task_type", "task_runs", ["task_type"])
    op.create_index("ix_task_runs_entity_type", "task_runs", ["entity_type"])
    op.create_index("ix_task_runs_entity_id", "task_runs", ["entity_id"])
    op.create_index("ix_task_runs_status", "task_runs", ["status"])

    op.add_column("publishing_channels", sa.Column("role", sa.String(16), nullable=False, server_default="review"))
    op.add_column("publishing_channels", sa.Column("adapter_type", sa.String(32), nullable=False, server_default="onebot"))
    op.add_column("publishing_channels", sa.Column("endpoint_url", sa.Text(), nullable=True))
    op.add_column("publishing_channels", sa.Column("auth_config", postgresql.JSONB, nullable=True))
    op.add_column("publishing_channels", sa.Column("routing_config", postgresql.JSONB, nullable=True))
    op.add_column("publishing_channels", sa.Column("message_preset", postgresql.JSONB, nullable=True))
    op.create_index("ix_publishing_channels_role", "publishing_channels", ["role"])
    op.create_index("ix_publishing_channels_adapter_type", "publishing_channels", ["adapter_type"])

    op.execute(
        """
        UPDATE publishing_channels
        SET endpoint_url = base_url,
            auth_config = CASE
                WHEN access_token IS NOT NULL AND access_token <> '' THEN jsonb_build_object('access_token', access_token)
                ELSE NULL
            END,
            routing_config = jsonb_build_object(
                'target_type', COALESCE(target_type, 'group'),
                'target_id', COALESCE(target_id, '')
            )
        """
    )

    op.alter_column("publishing_channels", "base_url", existing_type=sa.String(length=512), nullable=True)
    op.alter_column("publishing_channels", "target_type", existing_type=sa.String(length=16), nullable=True)
    op.alter_column("publishing_channels", "target_id", existing_type=sa.String(length=64), nullable=True)

    op.add_column("publishing_jobs", sa.Column("review_channel_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("publishing_jobs", sa.Column("dispatch_channel_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("publishing_jobs", sa.Column("source_platform_id", sa.String(80), nullable=True))
    op.add_column("publishing_jobs", sa.Column("payload_snapshot", postgresql.JSONB, nullable=True))
    op.add_column("publishing_jobs", sa.Column("review_status", sa.String(20), nullable=False, server_default="queued"))
    op.add_column("publishing_jobs", sa.Column("approval_status", sa.String(20), nullable=False, server_default="pending"))
    op.add_column("publishing_jobs", sa.Column("dispatch_status", sa.String(20), nullable=False, server_default="not_requested"))
    op.add_column("publishing_jobs", sa.Column("retry_count_review", sa.Integer(), nullable=False, server_default=sa.text("0")))
    op.add_column("publishing_jobs", sa.Column("retry_count_dispatch", sa.Integer(), nullable=False, server_default=sa.text("0")))
    op.add_column("publishing_jobs", sa.Column("remote_refs", postgresql.JSONB, nullable=True))
    op.add_column("publishing_jobs", sa.Column("last_error", postgresql.JSONB, nullable=True))
    op.add_column("publishing_jobs", sa.Column("review_delivered_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("publishing_jobs", sa.Column("dispatch_delivered_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_publishing_jobs_review_channel_id", "publishing_jobs", ["review_channel_id"])
    op.create_index("ix_publishing_jobs_dispatch_channel_id", "publishing_jobs", ["dispatch_channel_id"])
    op.create_index("ix_publishing_jobs_source_platform_id", "publishing_jobs", ["source_platform_id"])
    op.create_index("ix_publishing_jobs_review_status", "publishing_jobs", ["review_status"])
    op.create_index("ix_publishing_jobs_approval_status", "publishing_jobs", ["approval_status"])
    op.create_index("ix_publishing_jobs_dispatch_status", "publishing_jobs", ["dispatch_status"])

    op.execute(
        """
        UPDATE publishing_jobs
        SET review_channel_id = channel_id,
            payload_snapshot = jsonb_build_object(
                'creation_id', creation_id::text,
                'title', '',
                'content', '',
                'tags', '[]'::jsonb
            ),
            review_status = CASE status
                WHEN 'pending' THEN 'queued'
                WHEN 'sending' THEN 'sending'
                WHEN 'sent' THEN 'delivered'
                WHEN 'confirmed' THEN 'delivered'
                WHEN 'failed' THEN 'failed'
                ELSE 'queued'
            END,
            approval_status = CASE status
                WHEN 'confirmed' THEN 'confirmed'
                ELSE 'pending'
            END,
            dispatch_status = 'not_requested',
            retry_count_review = COALESCE(retry_count, 0),
            review_delivered_at = sent_at,
            last_error = error_log
        """
    )

    op.alter_column("publishing_jobs", "review_channel_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
    op.alter_column("publishing_jobs", "payload_snapshot", existing_type=postgresql.JSONB, nullable=False)


def downgrade() -> None:
    op.drop_index("ix_publishing_jobs_dispatch_status", table_name="publishing_jobs")
    op.drop_index("ix_publishing_jobs_approval_status", table_name="publishing_jobs")
    op.drop_index("ix_publishing_jobs_review_status", table_name="publishing_jobs")
    op.drop_index("ix_publishing_jobs_source_platform_id", table_name="publishing_jobs")
    op.drop_index("ix_publishing_jobs_dispatch_channel_id", table_name="publishing_jobs")
    op.drop_index("ix_publishing_jobs_review_channel_id", table_name="publishing_jobs")
    op.drop_column("publishing_jobs", "dispatch_delivered_at")
    op.drop_column("publishing_jobs", "review_delivered_at")
    op.drop_column("publishing_jobs", "last_error")
    op.drop_column("publishing_jobs", "remote_refs")
    op.drop_column("publishing_jobs", "retry_count_dispatch")
    op.drop_column("publishing_jobs", "retry_count_review")
    op.drop_column("publishing_jobs", "dispatch_status")
    op.drop_column("publishing_jobs", "approval_status")
    op.drop_column("publishing_jobs", "review_status")
    op.drop_column("publishing_jobs", "payload_snapshot")
    op.drop_column("publishing_jobs", "source_platform_id")
    op.drop_column("publishing_jobs", "dispatch_channel_id")
    op.drop_column("publishing_jobs", "review_channel_id")

    op.drop_index("ix_publishing_channels_adapter_type", table_name="publishing_channels")
    op.drop_index("ix_publishing_channels_role", table_name="publishing_channels")
    op.drop_column("publishing_channels", "message_preset")
    op.drop_column("publishing_channels", "routing_config")
    op.drop_column("publishing_channels", "auth_config")
    op.drop_column("publishing_channels", "endpoint_url")
    op.drop_column("publishing_channels", "adapter_type")
    op.drop_column("publishing_channels", "role")

    op.drop_index("ix_task_runs_status", table_name="task_runs")
    op.drop_index("ix_task_runs_entity_id", table_name="task_runs")
    op.drop_index("ix_task_runs_entity_type", table_name="task_runs")
    op.drop_index("ix_task_runs_task_type", table_name="task_runs")
    op.drop_table("task_runs")
