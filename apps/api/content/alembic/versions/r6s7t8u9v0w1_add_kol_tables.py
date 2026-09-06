"""Add KOL profile and merchant relation tables.

Revision ID: r6s7t8u9v0w1
Revises: p4q5r6s7t8u9
Create Date: 2026-05-14
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "r6s7t8u9v0w1"
down_revision = "p4q5r6s7t8u9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kol_profiles",
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("handle", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("niche", sa.String(length=64), nullable=False),
        sa.Column("follower_count", sa.Integer(), nullable=True),
        sa.Column("avg_views", sa.Integer(), nullable=True),
        sa.Column("engagement_rate", sa.Float(), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("region", sa.String(length=64), nullable=True),
        sa.Column("price_tier", sa.String(length=32), nullable=True),
        sa.Column("content_style_tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("profile_url", sa.String(length=1024), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("platform", "handle", name="uq_kol_profiles_platform_handle"),
    )
    op.create_index("ix_kol_profiles_platform", "kol_profiles", ["platform"])
    op.create_index("ix_kol_profiles_niche", "kol_profiles", ["niche"])

    op.create_table(
        "merchant_kol_relations",
        sa.Column("merchant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kol_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_preferred", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("fit_score", sa.Float(), nullable=True),
        sa.Column("average_roi_p50", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["kol_profile_id"], ["kol_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "merchant_id",
            "kol_profile_id",
            name="uq_merchant_kol_relations_merchant_profile",
        ),
    )
    op.create_index(
        "ix_merchant_kol_relations_merchant_id",
        "merchant_kol_relations",
        ["merchant_id"],
    )
    op.create_index(
        "ix_merchant_kol_relations_kol_profile_id",
        "merchant_kol_relations",
        ["kol_profile_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_merchant_kol_relations_kol_profile_id", table_name="merchant_kol_relations")
    op.drop_index("ix_merchant_kol_relations_merchant_id", table_name="merchant_kol_relations")
    op.drop_table("merchant_kol_relations")

    op.drop_index("ix_kol_profiles_niche", table_name="kol_profiles")
    op.drop_index("ix_kol_profiles_platform", table_name="kol_profiles")
    op.drop_table("kol_profiles")
