"""White-label platform core: accounts, presets, quotas, audit

Revision ID: m4n5o6p7q8r9
Revises: i2x3y4z5a6b7
Create Date: 2026-05-10
"""

from __future__ import annotations

import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "m4n5o6p7q8r9"
down_revision = "i2x3y4z5a6b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_quota_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("daily_image_requests", sa.Integer(), nullable=True),
        sa.Column("daily_video_requests", sa.Integer(), nullable=True),
        sa.Column("daily_tts_characters", sa.Integer(), nullable=True),
        sa.Column("max_concurrent_jobs", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    op.add_column("users", sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("users", sa.Column("merchant_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("users", sa.Column("quota_policy_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_users_merchant_id", "users", ["merchant_id"])
    op.create_index("ix_users_quota_policy_id", "users", ["quota_policy_id"])
    op.create_foreign_key("fk_users_merchant_id", "users", "merchants", ["merchant_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_users_quota_policy_id", "users", "account_quota_policies", ["quota_policy_id"], ["id"], ondelete="SET NULL")

    op.add_column("media_provider_configs", sa.Column("provider_kind", sa.String(length=32), nullable=True))
    op.add_column("media_provider_configs", sa.Column("provider_code", sa.String(length=64), nullable=True))
    op.add_column("media_provider_configs", sa.Column("display_name_internal", sa.String(length=255), nullable=True))
    op.add_column("media_provider_configs", sa.Column("is_internal_only", sa.Boolean(), nullable=False, server_default=sa.text("true")))
    op.create_index("ix_media_provider_configs_provider_kind", "media_provider_configs", ["provider_kind"])
    op.create_index("ix_media_provider_configs_provider_code", "media_provider_configs", ["provider_code"])

    op.create_table(
        "capability_presets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("capability", sa.String(length=32), nullable=False),
        sa.Column("preset_name", sa.String(length=120), nullable=False),
        sa.Column("provider_config_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("quota_policy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("model_code", sa.String(length=128), nullable=True),
        sa.Column("voice_id", sa.String(length=128), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["provider_config_id"], ["media_provider_configs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["quota_policy_id"], ["account_quota_policies.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_capability_presets_capability", "capability_presets", ["capability"])
    op.create_index("ix_capability_presets_provider_config_id", "capability_presets", ["provider_config_id"])
    op.create_index("ix_capability_presets_quota_policy_id", "capability_presets", ["quota_policy_id"])

    op.create_table(
        "usage_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("merchant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("capability", sa.String(length=32), nullable=False),
        sa.Column("preset_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provider_code", sa.String(length=64), nullable=True),
        sa.Column("model_code", sa.String(length=128), nullable=True),
        sa.Column("request_units", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("output_units", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="submitted"),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("object_type", sa.String(length=32), nullable=True),
        sa.Column("object_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("detail_json", postgresql.JSONB, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["preset_id"], ["capability_presets.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_usage_events_account_id", "usage_events", ["account_id"])
    op.create_index("ix_usage_events_merchant_id", "usage_events", ["merchant_id"])
    op.create_index("ix_usage_events_capability", "usage_events", ["capability"])
    op.create_index("ix_usage_events_preset_id", "usage_events", ["preset_id"])
    op.create_index("ix_usage_events_status", "usage_events", ["status"])
    op.create_index("ix_usage_events_object_id", "usage_events", ["object_id"])

    op.create_table(
        "content_audit_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("merchant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("capability", sa.String(length=32), nullable=True),
        sa.Column("object_type", sa.String(length=32), nullable=False),
        sa.Column("object_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="created"),
        sa.Column("request_summary", sa.Text(), nullable=True),
        sa.Column("output_summary", sa.Text(), nullable=True),
        sa.Column("moderation_flags", postgresql.JSONB, nullable=True),
        sa.Column("operator_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_content_audit_records_account_id", "content_audit_records", ["account_id"])
    op.create_index("ix_content_audit_records_merchant_id", "content_audit_records", ["merchant_id"])
    op.create_index("ix_content_audit_records_capability", "content_audit_records", ["capability"])
    op.create_index("ix_content_audit_records_object_type", "content_audit_records", ["object_type"])
    op.create_index("ix_content_audit_records_object_id", "content_audit_records", ["object_id"])
    op.create_index("ix_content_audit_records_status", "content_audit_records", ["status"])

    op.execute(
        """
        UPDATE media_provider_configs
        SET provider_code = provider,
            provider_kind = CASE
                WHEN provider = 'openai_image' THEN 'image'
                WHEN provider = 'google' THEN 'video_gen'
                WHEN provider = 'chanjing' THEN 'avatar_video'
                WHEN provider = 'jogg' THEN 'avatar_video'
                ELSE provider_kind
            END,
            display_name_internal = COALESCE(display_name_internal, label)
        """
    )

    bind = op.get_bind()
    users = list(bind.execute(sa.text("SELECT id FROM users WHERE merchant_id IS NULL")))
    for row in users:
        merchant_id = uuid.uuid4()
        bind.execute(
            sa.text(
                """
                INSERT INTO merchants (
                    id, name, merchant_type, default_locale, created_at, updated_at
                ) VALUES (
                    :id, :name, 'goods', 'zh-CN', now(), now()
                )
                """
            ),
            {"id": merchant_id, "name": "My Workspace"},
        )
        bind.execute(
            sa.text("UPDATE users SET merchant_id = :merchant_id, is_admin = true WHERE id = :user_id"),
            {"merchant_id": merchant_id, "user_id": row.id},
        )

    default_policy_id = uuid.uuid4()
    bind.execute(
        sa.text(
            """
            INSERT INTO account_quota_policies (
                id, name, daily_image_requests, daily_video_requests, daily_tts_characters,
                max_concurrent_jobs, is_active, created_at, updated_at
            ) VALUES (
                :id, 'Standard', 200, 80, 200000, 5, true, now(), now()
            )
            """
        ),
        {"id": default_policy_id},
    )

    defaults = list(
        bind.execute(
            sa.text(
                """
                SELECT capability, provider_config_id, model_code, voice_id
                FROM media_capability_defaults
                """
            )
        )
    )
    for row in defaults:
        bind.execute(
            sa.text(
                """
                INSERT INTO capability_presets (
                    id, capability, preset_name, provider_config_id, quota_policy_id,
                    model_code, voice_id, is_default, is_active, created_at, updated_at
                ) VALUES (
                    :id, :capability, :preset_name, :provider_config_id, NULL,
                    :model_code, :voice_id, true, true, now(), now()
                )
                """
            ),
            {
                "id": uuid.uuid4(),
                "capability": row.capability,
                "preset_name": f"default-{row.capability}",
                "provider_config_id": row.provider_config_id,
                "model_code": row.model_code,
                "voice_id": row.voice_id,
            },
        )


def downgrade() -> None:
    op.drop_index("ix_content_audit_records_status", table_name="content_audit_records")
    op.drop_index("ix_content_audit_records_object_id", table_name="content_audit_records")
    op.drop_index("ix_content_audit_records_object_type", table_name="content_audit_records")
    op.drop_index("ix_content_audit_records_capability", table_name="content_audit_records")
    op.drop_index("ix_content_audit_records_merchant_id", table_name="content_audit_records")
    op.drop_index("ix_content_audit_records_account_id", table_name="content_audit_records")
    op.drop_table("content_audit_records")

    op.drop_index("ix_usage_events_object_id", table_name="usage_events")
    op.drop_index("ix_usage_events_status", table_name="usage_events")
    op.drop_index("ix_usage_events_preset_id", table_name="usage_events")
    op.drop_index("ix_usage_events_capability", table_name="usage_events")
    op.drop_index("ix_usage_events_merchant_id", table_name="usage_events")
    op.drop_index("ix_usage_events_account_id", table_name="usage_events")
    op.drop_table("usage_events")

    op.drop_index("ix_capability_presets_quota_policy_id", table_name="capability_presets")
    op.drop_index("ix_capability_presets_provider_config_id", table_name="capability_presets")
    op.drop_index("ix_capability_presets_capability", table_name="capability_presets")
    op.drop_table("capability_presets")

    op.drop_index("ix_media_provider_configs_provider_code", table_name="media_provider_configs")
    op.drop_index("ix_media_provider_configs_provider_kind", table_name="media_provider_configs")
    op.drop_column("media_provider_configs", "is_internal_only")
    op.drop_column("media_provider_configs", "display_name_internal")
    op.drop_column("media_provider_configs", "provider_code")
    op.drop_column("media_provider_configs", "provider_kind")

    op.drop_constraint("fk_users_quota_policy_id", "users", type_="foreignkey")
    op.drop_constraint("fk_users_merchant_id", "users", type_="foreignkey")
    op.drop_index("ix_users_quota_policy_id", table_name="users")
    op.drop_index("ix_users_merchant_id", table_name="users")
    op.drop_column("users", "quota_policy_id")
    op.drop_column("users", "merchant_id")
    op.drop_column("users", "is_admin")

    op.drop_table("account_quota_policies")
