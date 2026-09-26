"""
为 finished_videos 增加 original_filename 字段。

原因：成片上传已改为真实视频语义，需保留上传时的原始文件名，
供前端展示、下载命名和播放器/附件信息展示使用。
"""
from alembic import op
import sqlalchemy as sa

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "finished_videos",
        sa.Column("original_filename", sa.String(255), nullable=False, server_default=""),
        schema="dam",
    )


def downgrade() -> None:
    op.drop_column("finished_videos", "original_filename", schema="dam")
