"""complete workspace profile column migration

Revision ID: ws2_workspace_profile_columns
Revises: ws1_workspace_contract
Create Date: 2026-06-07
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "ws2_workspace_profile_columns"
down_revision: Union[str, None] = "ws1_workspace_contract"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _add_column_if_missing(table: str, column: sa.Column) -> None:
    if column.name not in _columns(table):
        op.add_column(table, column)


def upgrade() -> None:
    columns = _columns("workspaces")
    if "merchant_type" in columns and "workspace_type" not in columns:
        op.alter_column("workspaces", "merchant_type", new_column_name="workspace_type")

    _add_column_if_missing(
        "workspaces",
        sa.Column("workspace_type", sa.String(length=32), nullable=False, server_default="goods"),
    )
    _add_column_if_missing(
        "workspaces",
        sa.Column("default_locale", sa.String(length=16), nullable=False, server_default="zh-CN"),
    )
    _add_column_if_missing("workspaces", sa.Column("supported_locales", postgresql.JSONB(), nullable=True))
    _add_column_if_missing("workspaces", sa.Column("brand_profile_json", postgresql.JSONB(), nullable=True))
    _add_column_if_missing("workspaces", sa.Column("tone_profile_json", postgresql.JSONB(), nullable=True))
    _add_column_if_missing("workspaces", sa.Column("compliance_profile_json", postgresql.JSONB(), nullable=True))
    _add_column_if_missing(
        "workspaces",
        sa.Column("is_test", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    _add_column_if_missing(
        "workspaces",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    columns = _columns("workspaces")
    if "workspace_type" in columns and "merchant_type" not in columns:
        op.alter_column("workspaces", "workspace_type", new_column_name="merchant_type")
