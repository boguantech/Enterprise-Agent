"""Lease the existing visual and folder tasks."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("upload_tasks", "folder_download_tasks"):
        op.add_column(table, sa.Column("lease_token", postgresql.UUID(as_uuid=True), nullable=True), schema="dam")
        op.add_column(table, sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True), schema="dam")
        op.create_index(f"ix_dam_{table}_lease_expires_at", table, ["lease_expires_at"], schema="dam")
    op.execute("UPDATE dam.media_tags SET source='vision_llm' WHERE source='qwen_vl'")


def downgrade():
    for table in ("upload_tasks", "folder_download_tasks"):
        if op.get_bind().execute(sa.text(f"SELECT EXISTS (SELECT 1 FROM dam.{table} WHERE lease_token IS NOT NULL)")).scalar():
            raise RuntimeError("MIGRATION_012_DOWNGRADE_REFUSED_ACTIVE_LEASES")
    for table in ("folder_download_tasks", "upload_tasks"):
        op.drop_index(f"ix_dam_{table}_lease_expires_at", table_name=table, schema="dam")
        op.drop_column(table, "lease_expires_at", schema="dam")
        op.drop_column(table, "lease_token", schema="dam")
