"""Add transitional Provider–Workspace authorizations and encrypted secret metadata."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import uuid


revision = "prov1_workspace_authorizations"
down_revision = "assistant2_pi_memory_contract"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    return column in {item["name"] for item in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    op.create_table(
        "provider_workspace_authorizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("provider_kind", sa.String(length=16), nullable=False),
        sa.Column("provider_config_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("capability_scope", postgresql.JSONB(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.String(length=600), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "provider_kind",
            "provider_config_id",
            "workspace_id",
            name="uq_provider_workspace_authorization",
        ),
    )
    op.create_index(
        "ix_provider_workspace_authorizations_lookup",
        "provider_workspace_authorizations",
        ["provider_kind", "provider_config_id", "workspace_id", "is_active"],
    )

    for table in ("llm_configs", "media_provider_configs"):
        if not _has_column(table, "secret_version"):
            op.add_column(table, sa.Column("secret_version", sa.String(length=32), nullable=True))
        if not _has_column(table, "secret_redacted"):
            op.add_column(
                table,
                sa.Column("secret_redacted", sa.Boolean(), nullable=False, server_default=sa.false()),
            )
    if not _has_column("usage_events", "usage_ref"):
        op.add_column(
            "usage_events",
            sa.Column("usage_ref", sa.String(length=160), nullable=True),
        )
        op.create_index("ix_usage_events_usage_ref", "usage_events", ["usage_ref"])

    from app.application.channel_secrets import encrypt_secret, encrypt_secret_map

    bind = op.get_bind()
    for row in bind.execute(sa.text("SELECT id, api_key FROM llm_configs")).mappings():
        value = str(row["api_key"] or "").strip()
        if value:
            bind.execute(
                sa.text(
                    "UPDATE llm_configs SET api_key = :value, secret_version = :version, "
                    "secret_redacted = TRUE WHERE id = :id"
                ),
                {
                    "value": encrypt_secret(value),
                    "version": "enc:v1",
                    "id": row["id"],
                },
            )

    for row in bind.execute(sa.text("SELECT id, credentials FROM media_provider_configs")).mappings():
        encrypted = encrypt_secret_map(row["credentials"] or {})
        bind.execute(
            sa.text(
                "UPDATE media_provider_configs SET credentials = :value, secret_version = :version, "
                "secret_redacted = TRUE WHERE id = :id"
            ).bindparams(sa.bindparam("value", type_=postgresql.JSONB())),
            {"value": encrypted, "version": "enc:v1", "id": row["id"]},
        )

    # Existing provider rows represented the old global pool. Preserve that
    # behavior as explicit authorization for every existing Workspace, while
    # leaving providers without any Workspace as blocked rather than guessing
    # an owner. The counts are emitted for migration evidence.
    workspace_ids = [
        row["id"] for row in bind.execute(sa.text("SELECT id FROM workspaces")).mappings()
    ]
    mapping_count = 0
    for provider_kind, table in (("llm", "llm_configs"), ("media", "media_provider_configs")):
        provider_rows = bind.execute(
            sa.text(f"SELECT id FROM {table} WHERE is_active = TRUE")
        ).mappings()
        for provider in provider_rows:
            for workspace_id in workspace_ids:
                result = bind.execute(
                    sa.text(
                        "INSERT INTO provider_workspace_authorizations "
                        "(id, created_at, updated_at, provider_kind, provider_config_id, workspace_id, "
                        "capability_scope, is_active) VALUES "
                        "(:id, NOW(), NOW(), :provider_kind, :provider_config_id, :workspace_id, "
                        ":capability_scope, TRUE) ON CONFLICT "
                        "(provider_kind, provider_config_id, workspace_id) DO NOTHING"
                    ).bindparams(
                        sa.bindparam("capability_scope", type_=postgresql.JSONB())
                    ),
                    {
                        "id": uuid.uuid4(),
                        "provider_kind": provider_kind,
                        "provider_config_id": provider["id"],
                        "workspace_id": workspace_id,
                        "capability_scope": None,
                    },
                )
                mapping_count += result.rowcount or 0
    print(
        f"provider authorization backfill: workspaces={len(workspace_ids)} "
        f"created={mapping_count}"
    )


def downgrade() -> None:
    if _has_column("usage_events", "usage_ref"):
        op.drop_index("ix_usage_events_usage_ref", table_name="usage_events")
        op.drop_column("usage_events", "usage_ref")
    for table in ("media_provider_configs", "llm_configs"):
        if _has_column(table, "secret_redacted"):
            op.drop_column(table, "secret_redacted")
        if _has_column(table, "secret_version"):
            op.drop_column(table, "secret_version")
    op.drop_index(
        "ix_provider_workspace_authorizations_lookup",
        table_name="provider_workspace_authorizations",
    )
    op.drop_table("provider_workspace_authorizations")
