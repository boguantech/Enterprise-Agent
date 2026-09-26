"""Align media-script relations with the source-domain contract."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("media_script_relations", schema="dam")}
    indexes = {index["name"] for index in inspector.get_indexes("media_script_relations", schema="dam")}
    constraints = {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("media_script_relations", schema="dam")
    }
    if "source_domain" not in columns:
        op.add_column(
            "media_script_relations",
            sa.Column("source_domain", sa.String(20), nullable=True),
            schema="dam",
        )
    if "source_id" not in columns:
        op.add_column(
            "media_script_relations",
            sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
            schema="dam",
        )
    op.execute(
        "UPDATE dam.media_script_relations "
        "SET source_domain = 'content', source_id = content_publishing_job_id "
        "WHERE source_domain IS NULL OR source_id IS NULL"
    )
    op.alter_column("media_script_relations", "source_domain", nullable=False, schema="dam")
    op.alter_column("media_script_relations", "source_id", nullable=False, schema="dam")
    op.alter_column("media_script_relations", "content_publishing_job_id", nullable=True, schema="dam")
    if "uq_media_script_relation" in constraints:
        op.drop_constraint("uq_media_script_relation", "media_script_relations", schema="dam", type_="unique")
    op.create_unique_constraint(
        "uq_media_script_relation",
        "media_script_relations",
        ["workspace_id", "media_file_id", "source_domain", "source_id"],
        schema="dam",
    )
    if "ix_media_script_relations_source_id" not in indexes:
        op.create_index(
            "ix_media_script_relations_source_id",
            "media_script_relations",
            ["source_id"],
            schema="dam",
        )


def downgrade() -> None:
    # The pre-011 schema cannot represent DAM-local source relations. Refuse
    # deterministically before any DDL when such rows coexist with Content
    # relations, preserving the domain facts for a forward fix.
    bind = op.get_bind()
    unsafe = bind.execute(sa.text(
        "SELECT 1 FROM dam.media_script_relations "
        "WHERE source_domain <> 'content' OR source_id <> content_publishing_job_id "
        "LIMIT 1"
    )).first()
    if unsafe:
        raise RuntimeError("MIGRATION_011_DOWNGRADE_REFUSED_DAM_SOURCE_RELATIONS")
    op.drop_index("ix_media_script_relations_source_id", table_name="media_script_relations", schema="dam")
    op.drop_constraint("uq_media_script_relation", "media_script_relations", schema="dam", type_="unique")
    op.create_unique_constraint(
        "uq_media_script_relation",
        "media_script_relations",
        ["workspace_id", "media_file_id", "content_publishing_job_id"],
        schema="dam",
    )
    op.alter_column("media_script_relations", "content_publishing_job_id", nullable=False, schema="dam")
    op.drop_column("media_script_relations", "source_id", schema="dam")
    op.drop_column("media_script_relations", "source_domain", schema="dam")
