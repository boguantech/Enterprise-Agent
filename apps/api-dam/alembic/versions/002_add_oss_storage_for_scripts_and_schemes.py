"""
添加脚本和方案的 OSS 存储支持。

1. upload_tasks 表增加 resource_type 字段（枚举: media/script/scheme）
2. 新建 scripts 表（拍摄脚本）
3. review_tasks 表增加方案附件字段（scheme_storage_key/scheme_filename/scheme_size）
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    # 1. upload_tasks 增加 resource_type 和关联字段
    op.add_column(
        "upload_tasks",
        sa.Column("resource_type", sa.String(20), nullable=False, server_default="media"),
        schema="dam",
    )
    op.add_column(
        "upload_tasks",
        sa.Column("script_id", UUID, nullable=True),
        schema="dam",
    )
    op.add_column(
        "upload_tasks",
        sa.Column("review_task_id", UUID, nullable=True),
        schema="dam",
    )

    # 2. 新建 scripts 表（拍摄脚本）
    op.create_table(
        "scripts",
        sa.Column("id", UUID, primary_key=True, nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", UUID, sa.ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text, nullable=True),  # 脚本文本内容
        sa.Column("storage_key", sa.String(500), nullable=True),  # OSS 附件路径
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("file_size", sa.BigInteger, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending_review"),  # pending_review/approved/rejected/archived
        sa.Column("source", sa.String(30), nullable=False, server_default="dam_local"),
        sa.Column("created_by", UUID, sa.ForeignKey("dam.users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="dam",
    )
    op.create_index("ix_scripts_workspace_id", "scripts", ["workspace_id"], schema="dam")
    op.create_index("ix_scripts_created_by", "scripts", ["created_by"], schema="dam")

    # 3. review_tasks 增加方案附件字段
    op.add_column(
        "review_tasks",
        sa.Column("scheme_storage_key", sa.String(500), nullable=True),
        schema="dam",
    )
    op.add_column(
        "review_tasks",
        sa.Column("scheme_filename", sa.String(255), nullable=True),
        schema="dam",
    )
    op.add_column(
        "review_tasks",
        sa.Column("scheme_size", sa.BigInteger, nullable=True),
        schema="dam",
    )


def downgrade() -> None:
    op.drop_column("review_tasks", "scheme_size", schema="dam")
    op.drop_column("review_tasks", "scheme_filename", schema="dam")
    op.drop_column("review_tasks", "scheme_storage_key", schema="dam")

    op.drop_index("ix_scripts_created_by", table_name="scripts", schema="dam")
    op.drop_index("ix_scripts_workspace_id", table_name="scripts", schema="dam")
    op.drop_table("scripts", schema="dam")

    op.drop_column("upload_tasks", "review_task_id", schema="dam")
    op.drop_column("upload_tasks", "script_id", schema="dam")
    op.drop_column("upload_tasks", "resource_type", schema="dam")
