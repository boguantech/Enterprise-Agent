"""
Alembic 初始迁移：DAM 域全部表。
包含: users, workspaces, workspace_members, upload_tasks, media_files,
      media_tags, tag_dimensions, tag_options, finished_videos, review_tasks,
      folder_download_tasks
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def _uuid_pk() -> sa.Column:
    return sa.Column(
        "id",
        UUID,
        primary_key=True,
        nullable=False,
        server_default=sa.text("gen_random_uuid()"),
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE SCHEMA IF NOT EXISTS dam")

    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        _uuid_pk(),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_super_admin", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )

    # ── workspaces ────────────────────────────────────────────────────────────
    op.create_table(
        "workspaces",
        _uuid_pk(),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("content_enabled", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )

    # ── workspace_members ─────────────────────────────────────────────────────
    op.create_table(
        "workspace_members",
        _uuid_pk(),
        sa.Column("user_id", UUID, sa.ForeignKey("dam.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dam_role", sa.String(30), nullable=False, server_default="dam_pending"),
        sa.Column("content_role", sa.String(30), nullable=False, server_default="none"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "workspace_id", name="uq_workspace_member"),
        schema="dam",
    )
    op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"], schema="dam")
    op.create_index("ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"], schema="dam")

    # ── tag_dimensions ────────────────────────────────────────────────────────
    op.create_table(
        "tag_dimensions",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id"), nullable=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("ai_prompt", sa.Text, nullable=False, server_default=""),
        sa.Column("order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )

    # ── tag_options ───────────────────────────────────────────────────────────
    op.create_table(
        "tag_options",
        _uuid_pk(),
        sa.Column("dimension_id", UUID, sa.ForeignKey("dam.tag_dimensions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("value", sa.String(50), nullable=False),
        sa.Column("ai_style_prompt", sa.Text, nullable=False, server_default=""),
        sa.Column("order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_tag_options_dimension_id", "tag_options", ["dimension_id"], schema="dam")

    # ── upload_tasks ──────────────────────────────────────────────────────────
    op.create_table(
        "upload_tasks",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id"), nullable=False),
        sa.Column("uploaded_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("storage_key", sa.String(500), nullable=False, unique=True),
        sa.Column("original_filename", sa.String(255), nullable=False, server_default=""),
        sa.Column("content_type", sa.String(100), nullable=False, server_default=""),
        sa.Column("expected_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("actual_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("etag", sa.String(128), nullable=False, server_default=""),
        sa.Column("title", sa.String(255), nullable=False, server_default=""),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("folder_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("relative_path", sa.String(500), nullable=False, server_default=""),
        sa.Column("city", sa.String(100), nullable=False, server_default=""),
        sa.Column("script_ids_cache", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("tag_option_ids_cache", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("expire_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("callback_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text, nullable=False, server_default=""),
        sa.Column("media_file_id", UUID, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_upload_tasks_workspace_id", "upload_tasks", ["workspace_id"], schema="dam")
    op.create_index("ix_upload_tasks_status", "upload_tasks", ["status"], schema="dam")
    op.create_index("ix_upload_tasks_expire_at", "upload_tasks", ["expire_at"], schema="dam")

    # ── media_files ───────────────────────────────────────────────────────────
    op.create_table(
        "media_files",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False, server_default=""),
        sa.Column("storage_key", sa.String(500), nullable=False, unique=True),
        sa.Column("file_type", sa.String(20), nullable=False, server_default="other"),
        sa.Column("mime_type", sa.String(100), nullable=False, server_default=""),
        sa.Column("file_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("thumbnail_key", sa.String(500), nullable=True),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("folder_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("relative_path", sa.String(500), nullable=False, server_default=""),
        sa.Column("uploaded_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("upload_task_id", UUID, nullable=True),
        sa.Column("custom_tags", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_media_files_workspace_id", "media_files", ["workspace_id"], schema="dam")
    op.create_index("ix_media_files_uploaded_by", "media_files", ["uploaded_by"], schema="dam")
    op.create_index("ix_media_files_file_type", "media_files", ["file_type"], schema="dam")
    op.create_index("ix_media_files_created_at", "media_files", ["created_at"], schema="dam")
    op.create_index("ix_media_files_ws_folder", "media_files", ["workspace_id", "folder_name"], schema="dam")

    # ── foreign keys with circular references ─────────────────────────────────
    op.create_foreign_key(
        "fk_media_files_upload_task_id",
        "media_files",
        "upload_tasks",
        ["upload_task_id"],
        ["id"],
        source_schema="dam",
        referent_schema="dam",
    )
    op.create_foreign_key(
        "fk_upload_tasks_media_file_id",
        "upload_tasks",
        "media_files",
        ["media_file_id"],
        ["id"],
        source_schema="dam",
        referent_schema="dam",
    )

    # ── media_tags ────────────────────────────────────────────────────────────
    op.create_table(
        "media_tags",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id"), nullable=False),
        sa.Column("media_file_id", UUID, sa.ForeignKey("dam.media_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tag_option_id", UUID, sa.ForeignKey("dam.tag_options.id"), nullable=True),
        sa.Column("tag_text", sa.String(255), nullable=True),
        sa.Column("source", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("created_by", UUID, sa.ForeignKey("dam.users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_media_tags_media_file_id", "media_tags", ["media_file_id"], schema="dam")
    op.create_index("ix_media_tags_tag_option_id", "media_tags", ["tag_option_id"], schema="dam")

    # ── finished_videos ───────────────────────────────────────────────────────
    op.create_table(
        "finished_videos",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False, server_default=""),
        sa.Column("file_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("script_id", UUID, nullable=True),
        sa.Column("uploaded_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("review_status", sa.String(20), nullable=False, server_default="pending_review"),
        sa.Column("reject_reason", sa.Text, nullable=False, server_default=""),
        sa.Column("review_comment", sa.Text, nullable=False, server_default=""),
        sa.Column("reviewed_by", UUID, sa.ForeignKey("dam.users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_finished_videos_workspace_id", "finished_videos", ["workspace_id"], schema="dam")
    op.create_index("ix_finished_videos_review_status", "finished_videos", ["review_status"], schema="dam")

    # ── review_tasks ──────────────────────────────────────────────────────────
    op.create_table(
        "review_tasks",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id"), nullable=False),
        sa.Column("target_type", sa.String(30), nullable=False),
        sa.Column("target_id", UUID, nullable=False),
        sa.Column("source_domain", sa.String(20), nullable=False, server_default="dam"),
        sa.Column("display_title", sa.String(255), nullable=False, server_default=""),
        sa.Column("display_summary", sa.Text, nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending_review"),
        sa.Column("review_comment", sa.Text, nullable=False, server_default=""),
        sa.Column("reject_reason", sa.Text, nullable=False, server_default=""),
        sa.Column("created_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("reviewer_id", UUID, sa.ForeignKey("dam.users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_review_tasks_workspace_id", "review_tasks", ["workspace_id"], schema="dam")
    op.create_index("ix_review_tasks_target", "review_tasks", ["target_type", "target_id"], schema="dam")
    op.create_index("ix_review_tasks_status", "review_tasks", ["status"], schema="dam")

    # ── folder_download_tasks ─────────────────────────────────────────────────
    op.create_table(
        "folder_download_tasks",
        _uuid_pk(),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id"), nullable=False),
        sa.Column("requested_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("folder_name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("total_files", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("zip_storage_key", sa.String(500), nullable=False, server_default=""),
        sa.Column("zip_size", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_folder_download_tasks_status", "folder_download_tasks", ["status"], schema="dam")


def downgrade() -> None:
    op.drop_index("ix_folder_download_tasks_status", table_name="folder_download_tasks", schema="dam")
    op.drop_table("folder_download_tasks", schema="dam")

    op.drop_index("ix_review_tasks_status", table_name="review_tasks", schema="dam")
    op.drop_index("ix_review_tasks_target", table_name="review_tasks", schema="dam")
    op.drop_index("ix_review_tasks_workspace_id", table_name="review_tasks", schema="dam")
    op.drop_table("review_tasks", schema="dam")

    op.drop_index("ix_finished_videos_review_status", table_name="finished_videos", schema="dam")
    op.drop_index("ix_finished_videos_workspace_id", table_name="finished_videos", schema="dam")
    op.drop_table("finished_videos", schema="dam")

    op.drop_index("ix_media_tags_tag_option_id", table_name="media_tags", schema="dam")
    op.drop_index("ix_media_tags_media_file_id", table_name="media_tags", schema="dam")
    op.drop_table("media_tags", schema="dam")

    op.drop_constraint("fk_upload_tasks_media_file_id", "upload_tasks", schema="dam", type_="foreignkey")
    op.drop_constraint("fk_media_files_upload_task_id", "media_files", schema="dam", type_="foreignkey")
    op.drop_index("ix_media_files_ws_folder", table_name="media_files", schema="dam")
    op.drop_index("ix_media_files_created_at", table_name="media_files", schema="dam")
    op.drop_index("ix_media_files_file_type", table_name="media_files", schema="dam")
    op.drop_index("ix_media_files_uploaded_by", table_name="media_files", schema="dam")
    op.drop_index("ix_media_files_workspace_id", table_name="media_files", schema="dam")
    op.drop_table("media_files", schema="dam")

    op.drop_index("ix_upload_tasks_expire_at", table_name="upload_tasks", schema="dam")
    op.drop_index("ix_upload_tasks_status", table_name="upload_tasks", schema="dam")
    op.drop_index("ix_upload_tasks_workspace_id", table_name="upload_tasks", schema="dam")
    op.drop_table("upload_tasks", schema="dam")

    op.drop_index("ix_tag_options_dimension_id", table_name="tag_options", schema="dam")
    op.drop_table("tag_options", schema="dam")
    op.drop_table("tag_dimensions", schema="dam")

    op.drop_index("ix_workspace_members_workspace_id", table_name="workspace_members", schema="dam")
    op.drop_index("ix_workspace_members_user_id", table_name="workspace_members", schema="dam")
    op.drop_table("workspace_members", schema="dam")

    op.drop_table("workspaces", schema="dam")
    op.drop_table("users", schema="dam")
    op.execute("DROP SCHEMA IF EXISTS dam CASCADE")
