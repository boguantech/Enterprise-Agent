"""Add the Content-owned DAM integration foundation.

Revision ID: dam3_content_dam_foundation
Revises: dam2_nullable_compat_channel
Create Date: 2026-07-30
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "dam3_content_dam_foundation"
down_revision = "dam2_nullable_compat_channel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("dam_actor_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "dam_binding_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "users",
        sa.Column("dam_binding_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "uq_users_dam_actor_id_not_null",
        "users",
        ["dam_actor_id"],
        unique=True,
        postgresql_where=sa.text("dam_actor_id IS NOT NULL"),
    )
    op.create_check_constraint(
        "ck_users_dam_binding_enabled_verified",
        "users",
        "NOT dam_binding_enabled OR "
        "(dam_actor_id IS NOT NULL AND dam_binding_verified_at IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_users_dam_binding_verified_actor",
        "users",
        "dam_binding_verified_at IS NULL OR dam_actor_id IS NOT NULL",
    )

    op.add_column(
        "workspaces",
        sa.Column("dam_workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "workspaces",
        sa.Column(
            "dam_binding_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "workspaces",
        sa.Column("dam_binding_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "uq_workspaces_dam_workspace_id_not_null",
        "workspaces",
        ["dam_workspace_id"],
        unique=True,
        postgresql_where=sa.text("dam_workspace_id IS NOT NULL"),
    )
    op.create_check_constraint(
        "ck_workspaces_dam_binding_enabled_verified",
        "workspaces",
        "NOT dam_binding_enabled OR "
        "(dam_workspace_id IS NOT NULL AND dam_binding_verified_at IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_workspaces_dam_binding_verified_workspace",
        "workspaces",
        "dam_binding_verified_at IS NULL OR dam_workspace_id IS NOT NULL",
    )

    op.add_column(
        "assets",
        sa.Column("source_domain", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "assets",
        sa.Column("source_resource_id", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "uq_assets_scope_dam_source_not_null",
        "assets",
        ["scope_type", "scope_id", "source_domain", "source_resource_id"],
        unique=True,
        postgresql_where=sa.text(
            "source_domain IS NOT NULL AND source_resource_id IS NOT NULL"
        ),
    )

    op.add_column(
        "publishing_jobs",
        sa.Column("snapshot_hash", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_publishing_jobs_snapshot_hash",
        "publishing_jobs",
        ["snapshot_hash"],
        unique=False,
    )

    duplicate_rows = op.get_bind().execute(
        sa.text(
            """
            SELECT unique_key, array_agg(id::text ORDER BY id) AS exact_ids
            FROM task_runs
            WHERE unique_key IS NOT NULL
              AND status IN ('pending', 'running')
            GROUP BY unique_key
            HAVING count(*) > 1
            ORDER BY unique_key
            """
        )
    ).all()
    if duplicate_rows:
        details = "; ".join(
            f"{row.unique_key}=[{','.join(row.exact_ids)}]" for row in duplicate_rows
        )
        raise RuntimeError(
            "active TaskRun duplicate unique_key rows must be adjudicated before "
            f"migration: {details}"
        )
    op.create_index(
        "uq_task_runs_active_unique_key",
        "task_runs",
        ["unique_key"],
        unique=True,
        postgresql_where=sa.text(
            "unique_key IS NOT NULL AND status IN ('pending', 'running')"
        ),
    )

    op.create_table(
        "inbound_dam_receipts",
        sa.Column("service_id", sa.String(length=32), nullable=False),
        sa.Column("key_id", sa.String(length=128), nullable=False),
        sa.Column("nonce", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dam_workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("request_body_hash", sa.String(length=64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=True),
        sa.Column("safe_response_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(nonce IS NULL) <> (event_id IS NULL)",
            name="ck_inbound_dam_receipt_exactly_one_key",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_inbound_dam_receipts_nonce",
        "inbound_dam_receipts",
        ["service_id", "key_id", "nonce"],
        unique=True,
        postgresql_where=sa.text("nonce IS NOT NULL"),
    )
    op.create_index(
        "uq_inbound_dam_receipts_event",
        "inbound_dam_receipts",
        ["service_id", "event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
    )
    op.create_index(
        "ix_inbound_dam_receipts_expires_at",
        "inbound_dam_receipts",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    raise RuntimeError(
        "dam3_content_dam_foundation is expand-only; use a reviewed forward-fix"
    )
