"""add creation user rating

Revision ID: aa1bb2cc3dd4
Revises: z9y8x7w6v5u4
Create Date: 2026-06-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "aa1bb2cc3dd4"
down_revision: Union[str, None] = "z9y8x7w6v5u4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("creations", sa.Column("user_rating", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("creations", "user_rating")
