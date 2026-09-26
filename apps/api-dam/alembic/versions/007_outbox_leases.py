"""Add bounded outbox lease fields."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("integration_outbox", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True), schema="dam")
    op.add_column("integration_outbox", sa.Column("lease_token", postgresql.UUID(as_uuid=True), nullable=True), schema="dam")
    op.create_index("ix_integration_outbox_locked_until", "integration_outbox", ["locked_until"], schema="dam")
    op.create_index("ix_integration_outbox_lease_token", "integration_outbox", ["lease_token"], schema="dam")


def downgrade() -> None:
    op.drop_index("ix_integration_outbox_lease_token", table_name="integration_outbox", schema="dam")
    op.drop_index("ix_integration_outbox_locked_until", table_name="integration_outbox", schema="dam")
    op.drop_column("integration_outbox", "lease_token", schema="dam")
    op.drop_column("integration_outbox", "locked_until", schema="dam")
