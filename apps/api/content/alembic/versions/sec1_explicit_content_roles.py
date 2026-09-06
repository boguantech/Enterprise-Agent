"""Add explicit Content roles and domain enablement.

Revision ID: sec1_explicit_content_roles
Revises: pred2_provider_governance
"""

from alembic import op
import sqlalchemy as sa


revision = "sec1_explicit_content_roles"
down_revision = "pred2_provider_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("content_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "users",
        sa.Column("content_role", sa.String(length=32), nullable=False, server_default="content_user"),
    )
    # is_admin is historical input only for this one-time migration. Runtime
    # authorization never reads it. Existing admins become Workspace admins;
    # configured platform owners are promoted explicitly on authenticated
    # sign-in, and new setup owners are created as super_admin.
    op.execute(
        "UPDATE users SET content_role = CASE "
        "WHEN is_admin = TRUE THEN 'workspace_admin' "
        "ELSE 'content_user' END"
    )
    op.create_check_constraint(
        "ck_users_content_role",
        "users",
        "content_role IN ('super_admin', 'workspace_admin', 'content_user')",
    )
    op.create_index("ix_users_content_enabled", "users", ["content_enabled"], unique=False)
    op.create_index("ix_users_content_role", "users", ["content_role"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_users_content_role", table_name="users")
    op.drop_index("ix_users_content_enabled", table_name="users")
    op.drop_constraint("ck_users_content_role", "users", type_="check")
    op.drop_column("users", "content_role")
    op.drop_column("users", "content_enabled")
