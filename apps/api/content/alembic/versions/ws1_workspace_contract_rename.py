"""rename merchant contract to workspace contract

Revision ID: ws1_workspace_contract
Revises: aa1bb2cc3dd4
Create Date: 2026-06-07
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ws1_workspace_contract"
down_revision: Union[str, None] = "aa1bb2cc3dd4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _rename_table(old: str, new: str) -> None:
    tables = _tables()
    if old in tables and new not in tables:
        op.rename_table(old, new)


def _rename_column(table: str, old: str, new: str) -> None:
    if table not in _tables():
        return
    columns = _columns(table)
    if old in columns and new not in columns:
        op.alter_column(table, old, new_column_name=new)


def upgrade() -> None:
    _rename_table("merchants", "workspaces")
    _rename_table("merchant_feishu_configs", "workspace_feishu_configs")
    _rename_table("merchant_kol_relations", "workspace_kol_relations")

    for table in [
        "users",
        "offers",
        "creations",
        "topic_plans",
        "strategy_units",
        "publishing_channels",
        "publishing_jobs",
        "usage_events",
        "content_audit_records",
        "assistant_threads",
        "assistant_messages",
        "assistant_memories",
        "memory_entries",
        "video_generation_jobs",
        "image_generation_jobs",
        "workspace_feishu_configs",
        "workspace_kol_relations",
    ]:
        _rename_column(table, "merchant_id", "workspace_id")

    if "workspaces" in _tables() and "is_active" not in _columns("workspaces"):
        op.add_column(
            "workspaces",
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        )


def downgrade() -> None:
    for table in [
        "users",
        "offers",
        "creations",
        "topic_plans",
        "strategy_units",
        "publishing_channels",
        "publishing_jobs",
        "usage_events",
        "content_audit_records",
        "assistant_threads",
        "assistant_messages",
        "assistant_memories",
        "memory_entries",
        "video_generation_jobs",
        "image_generation_jobs",
        "workspace_feishu_configs",
        "workspace_kol_relations",
    ]:
        _rename_column(table, "workspace_id", "merchant_id")

    _rename_table("workspace_kol_relations", "merchant_kol_relations")
    _rename_table("workspace_feishu_configs", "merchant_feishu_configs")
    _rename_table("workspaces", "merchants")
