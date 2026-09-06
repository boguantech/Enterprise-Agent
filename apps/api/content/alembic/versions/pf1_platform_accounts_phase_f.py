"""Add workspace platform accounts for external publishing

Revision ID: pf1_platform_accounts
Revises: st1_strategy_sim
Create Date: 2026-07-02
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "pf1_platform_accounts"
down_revision = "st1_strategy_sim"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("platform", sa.String(64), nullable=False),
        sa.Column("account_name", sa.String(128), nullable=False),
        sa.Column("remote_account_id", sa.String(128), nullable=True),
        sa.Column("auth_type", sa.String(32), nullable=False, server_default="browser_profile"),
        sa.Column("credentials", postgresql.JSONB, nullable=True),
        sa.Column("credential_meta", postgresql.JSONB, nullable=True),
        sa.Column("permissions_json", postgresql.JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "workspace_id",
            "platform",
            "account_name",
            name="uq_platform_accounts_workspace_platform_name",
        ),
    )
    op.create_index("ix_platform_accounts_workspace_id", "platform_accounts", ["workspace_id"])
    op.create_index("ix_platform_accounts_platform", "platform_accounts", ["platform"])
    op.create_index("ix_platform_accounts_remote_account_id", "platform_accounts", ["remote_account_id"])


def downgrade() -> None:
    op.drop_index("ix_platform_accounts_remote_account_id", table_name="platform_accounts")
    op.drop_index("ix_platform_accounts_platform", table_name="platform_accounts")
    op.drop_index("ix_platform_accounts_workspace_id", table_name="platform_accounts")
    op.drop_table("platform_accounts")
