"""One brand kit per workspace.

Revision ID: brand1_one_workspace_brand
Revises: dom1_domain_scoped_identity
Create Date: 2026-10-30
"""
from __future__ import annotations

from alembic import op


revision = "brand1_one_workspace_brand"
down_revision = "dom1_domain_scoped_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A workspace brand is the single company-level kit. Offer-scoped kits stay
    # unconstrained because a workspace has many products.
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_brandkits_one_workspace_brand "
        "ON brandkits (scope_id) WHERE scope_type = 'workspace'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_brandkits_one_workspace_brand")
