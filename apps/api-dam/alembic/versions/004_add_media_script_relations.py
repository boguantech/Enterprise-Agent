"""Add explicit Workspace-scoped MediaFile to Content script relations."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("upload_tasks", sa.Column("ai_tag_status", sa.String(20), nullable=False, server_default="not_requested"), schema="dam")
    op.add_column("upload_tasks", sa.Column("ai_tag_attempts", sa.Integer(), nullable=False, server_default="0"), schema="dam")
    op.add_column("upload_tasks", sa.Column("ai_tag_error", sa.Text(), nullable=False, server_default=""), schema="dam")
    op.create_table(
        "media_script_relations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("media_file_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("dam.media_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content_publishing_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("observed_snapshot_hash", sa.String(64), nullable=False),
        sa.Column("observed_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("dam.users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workspace_id", "media_file_id", "content_publishing_job_id",
                            name="uq_media_script_relation"),
        schema="dam",
    )
    op.create_index("ix_media_script_relations_workspace_id", "media_script_relations", ["workspace_id"], schema="dam")
    op.create_index("ix_media_script_relations_media_file_id", "media_script_relations", ["media_file_id"], schema="dam")
    op.create_index("ix_media_script_relations_content_job_id", "media_script_relations", ["content_publishing_job_id"], schema="dam")


def downgrade() -> None:
    op.drop_index("ix_media_script_relations_content_job_id", table_name="media_script_relations", schema="dam")
    op.drop_index("ix_media_script_relations_media_file_id", table_name="media_script_relations", schema="dam")
    op.drop_index("ix_media_script_relations_workspace_id", table_name="media_script_relations", schema="dam")
    op.drop_table("media_script_relations", schema="dam")
    op.drop_column("upload_tasks", "ai_tag_error", schema="dam")
    op.drop_column("upload_tasks", "ai_tag_attempts", schema="dam")
    op.drop_column("upload_tasks", "ai_tag_status", schema="dam")
