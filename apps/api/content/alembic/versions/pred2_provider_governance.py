"""Add global provider approval state for prediction routing."""

from alembic import op
import sqlalchemy as sa


revision = "pred2_provider_governance"
down_revision = "pred1_prediction_snapshots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "llm_configs",
        sa.Column("is_approved", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    # Existing active credentials were already the operator-approved runtime
    # pool before this explicit gate existed. New credentials default to false
    # and require a global-admin approval action.
    op.execute("UPDATE llm_configs SET is_approved = TRUE WHERE is_active = TRUE")


def downgrade() -> None:
    op.drop_column("llm_configs", "is_approved")
