"""Consolidate historical user/merchant bindings

Revision ID: n6p7q8r9s0t1
Revises: m4n5o6p7q8r9
Create Date: 2026-05-10
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "n6p7q8r9s0t1"
down_revision = "m4n5o6p7q8r9"
branch_labels = None
depends_on = None


def _collect_merchant_scores(bind) -> dict:
    scores = {
        row.id: 0
        for row in bind.execute(sa.text("SELECT id FROM merchants"))
    }
    queries = [
        "SELECT merchant_id AS merchant_id, COUNT(*) AS n FROM offers GROUP BY merchant_id",
        "SELECT merchant_id AS merchant_id, COUNT(*) AS n FROM creations GROUP BY merchant_id",
        "SELECT merchant_id AS merchant_id, COUNT(*) AS n FROM publishing_channels GROUP BY merchant_id",
        "SELECT merchant_id AS merchant_id, COUNT(*) AS n FROM publishing_jobs GROUP BY merchant_id",
        "SELECT merchant_id AS merchant_id, COUNT(*) AS n FROM usage_events GROUP BY merchant_id",
        "SELECT merchant_id AS merchant_id, COUNT(*) AS n FROM content_audit_records GROUP BY merchant_id",
        "SELECT scope_id AS merchant_id, COUNT(*) AS n FROM assets WHERE scope_type = 'merchant' GROUP BY scope_id",
        "SELECT scope_id AS merchant_id, COUNT(*) AS n FROM knowledge_items WHERE scope_type = 'merchant' GROUP BY scope_id",
    ]
    for query in queries:
        for row in bind.execute(sa.text(query)):
            scores[row.merchant_id] = scores.get(row.merchant_id, 0) + int(row.n or 0)
    return scores


def upgrade() -> None:
    bind = op.get_bind()
    scores = _collect_merchant_scores(bind)
    users = list(bind.execute(sa.text("SELECT id, merchant_id FROM users ORDER BY created_at ASC")))

    for row in users:
        current_merchant_id = row.merchant_id
        current_score = scores.get(current_merchant_id, 0) if current_merchant_id else 0
        if current_score > 0:
            continue
        candidates = [
            merchant_id
            for merchant_id, score in scores.items()
            if score > 0 and merchant_id != current_merchant_id
        ]
        if len(candidates) != 1:
            continue
        bind.execute(
            sa.text("UPDATE users SET merchant_id = :merchant_id WHERE id = :user_id"),
            {"merchant_id": candidates[0], "user_id": row.id},
        )

    bound_merchant_ids = {
        row.merchant_id
        for row in bind.execute(sa.text("SELECT merchant_id FROM users WHERE merchant_id IS NOT NULL"))
    }
    for merchant_id, score in scores.items():
        if score > 0 or merchant_id in bound_merchant_ids:
            continue
        bind.execute(
            sa.text("DELETE FROM merchants WHERE id = :merchant_id"),
            {"merchant_id": merchant_id},
        )


def downgrade() -> None:
    # Historical rebinding is intentionally non-reversible.
    pass
