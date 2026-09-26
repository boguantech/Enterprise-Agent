"""Introduce domain grants and explicit non-Content identities."""

from alembic import op
import sqlalchemy as sa

revision = "dom1_domain_scoped_identity"
# Must extend the current head.  Branching off ``sec2_drop_guest_access`` would
# create a parallel branch beside ``metric1 -> assistant1 -> assistant2 -> prov1``,
# leaving ``alembic upgrade head`` with two heads and the deployed database
# (already at ``prov1_workspace_authorizations``) unable to reach this revision.
down_revision = "prov1_workspace_authorizations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    folded = bind.execute(sa.text(
        "SELECT count(*) FROM users WHERE content_enabled = false AND content_role <> 'none'"
    )).scalar_one()
    print(f"domain-scoped migration: folding {folded} content_enabled=false rows")
    # Widen the CHECK first: folding a disabled account onto 'none' is only legal
    # once 'none' is an allowed value.
    op.drop_constraint("ck_users_content_role", "users", type_="check")
    op.create_check_constraint("ck_users_content_role", "users", "content_role IN ('none', 'super_admin', 'workspace_admin', 'content_user')")
    op.execute("UPDATE users SET content_role = 'none' WHERE content_enabled = false AND content_role <> 'none'")
    op.drop_index("ix_users_content_enabled", table_name="users", if_exists=True)
    op.drop_column("users", "content_enabled")
    op.create_table(
        "workspace_domain_grants",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("role_overrides", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("updated_by", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workspace_id", "domain", name="uq_workspace_domain_grants_workspace_domain"),
    )
    # Backfill: the domain gate fails closed, so a Workspace without a grant row
    # would silently lock out every account in it. Existing Workspaces keep the
    # Content domain they already served; the DAM domain is granted only where
    # the Workspace already had a verified DAM binding.
    op.execute(
        """
        INSERT INTO workspace_domain_grants (id, workspace_id, domain, enabled, role_overrides)
        SELECT gen_random_uuid(), w.id, 'content', true, '{}'::json
        FROM workspaces w
        """
    )
    op.execute(
        """
        INSERT INTO workspace_domain_grants (id, workspace_id, domain, enabled, role_overrides)
        SELECT gen_random_uuid(), w.id, 'dam', w.dam_binding_enabled, '{}'::json
        FROM workspaces w
        """
    )


def downgrade() -> None:
    op.drop_table("workspace_domain_grants")
    op.add_column("users", sa.Column("content_enabled", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.drop_constraint("ck_users_content_role", "users", type_="check")
    op.create_check_constraint("ck_users_content_role", "users", "content_role IN ('super_admin', 'workspace_admin', 'content_user')")
    op.create_index("ix_users_content_enabled", "users", ["content_enabled"], unique=False)
