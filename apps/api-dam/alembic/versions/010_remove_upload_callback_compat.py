"""Remove the obsolete object-storage callback compatibility column."""

from alembic import op


revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("upload_tasks", "callback_received_at", schema="dam")


def downgrade() -> None:
    # The callback path is intentionally not restored. A nullable column is
    # recreated only for database rollback compatibility with old snapshots.
    import sqlalchemy as sa

    op.add_column(
        "upload_tasks",
        sa.Column("callback_received_at", sa.DateTime(timezone=True), nullable=True),
        schema="dam",
    )
