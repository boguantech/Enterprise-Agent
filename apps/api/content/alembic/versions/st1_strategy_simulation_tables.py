"""Add strategy simulation review and learning tables

Revision ID: st1_strategy_sim
Revises: ws2_workspace_profile_columns
Create Date: 2026-06-17
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "st1_strategy_sim"
down_revision = "ws2_workspace_profile_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "strategy_simulation_reviews",
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("creation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("platform", sa.String(80), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("verdict", sa.String(32), nullable=True),
        sa.Column("verdict_reason", sa.Text(), nullable=True),
        sa.Column("risk_level", sa.String(32), nullable=True),
        sa.Column("raw_score", sa.Float(), nullable=True),
        sa.Column("adjusted_score", sa.Float(), nullable=True),
        sa.Column("oransim_request", postgresql.JSONB(), nullable=True),
        sa.Column("oransim_response", postgresql.JSONB(), nullable=True),
        sa.Column("per_platform_roi", postgresql.JSONB(), nullable=True),
        sa.Column("review_summary", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_strategy_simulation_reviews_workspace_id", "strategy_simulation_reviews", ["workspace_id"])
    op.create_index("ix_strategy_simulation_reviews_offer_id", "strategy_simulation_reviews", ["offer_id"])
    op.create_index("ix_strategy_simulation_reviews_creation_id", "strategy_simulation_reviews", ["creation_id"])
    op.create_index("ix_strategy_simulation_reviews_platform", "strategy_simulation_reviews", ["platform"])
    op.create_index("ix_strategy_simulation_reviews_status", "strategy_simulation_reviews", ["status"])
    op.create_index("ix_strategy_simulation_reviews_verdict", "strategy_simulation_reviews", ["verdict"])
    op.create_index("ix_strategy_simulation_reviews_risk_level", "strategy_simulation_reviews", ["risk_level"])

    op.create_table(
        "strategy_learning_weights",
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("offer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("platform_multipliers", postgresql.JSONB(), nullable=True),
        sa.Column("platform_roi_deltas", postgresql.JSONB(), nullable=True),
        sa.Column("platform_sample_counts", postgresql.JSONB(), nullable=True),
        sa.Column("learning_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("last_metrics_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workspace_id", "offer_id", name="uq_strategy_learning_weights_scope"),
    )
    op.create_index("ix_strategy_learning_weights_workspace_id", "strategy_learning_weights", ["workspace_id"])
    op.create_index("ix_strategy_learning_weights_offer_id", "strategy_learning_weights", ["offer_id"])
    op.add_column("offers", sa.Column("conv_value_cny", sa.Float(), nullable=True))
    op.add_column("offers", sa.Column("platform_budget_json", postgresql.JSONB(), nullable=True))
    op.add_column("offers", sa.Column("learning_rate_gamma", sa.Float(), nullable=True))
    op.add_column("offers", sa.Column("platform_target_roi_json", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("offers", "platform_target_roi_json")
    op.drop_column("offers", "learning_rate_gamma")
    op.drop_column("offers", "platform_budget_json")
    op.drop_column("offers", "conv_value_cny")
    op.drop_index("ix_strategy_learning_weights_offer_id", table_name="strategy_learning_weights")
    op.drop_index("ix_strategy_learning_weights_workspace_id", table_name="strategy_learning_weights")
    op.drop_table("strategy_learning_weights")
    op.drop_index("ix_strategy_simulation_reviews_risk_level", table_name="strategy_simulation_reviews")
    op.drop_index("ix_strategy_simulation_reviews_verdict", table_name="strategy_simulation_reviews")
    op.drop_index("ix_strategy_simulation_reviews_status", table_name="strategy_simulation_reviews")
    op.drop_index("ix_strategy_simulation_reviews_platform", table_name="strategy_simulation_reviews")
    op.drop_index("ix_strategy_simulation_reviews_creation_id", table_name="strategy_simulation_reviews")
    op.drop_index("ix_strategy_simulation_reviews_offer_id", table_name="strategy_simulation_reviews")
    op.drop_index("ix_strategy_simulation_reviews_workspace_id", table_name="strategy_simulation_reviews")
    op.drop_table("strategy_simulation_reviews")
