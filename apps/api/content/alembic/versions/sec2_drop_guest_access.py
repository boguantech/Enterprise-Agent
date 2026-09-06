"""Permanently remove Guest credentials and access storage.

Revision ID: sec2_drop_guest_access
Revises: sec1_explicit_content_roles
"""

from alembic import op


revision = "sec2_drop_guest_access"
down_revision = "sec1_explicit_content_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Dropping the table removes both the long-lived raw token and its hash in
    # one transaction. No data is copied or retained as a compatibility chain.
    op.execute("DROP TABLE IF EXISTS guest_access")


def downgrade() -> None:
    # Guest authentication was removed as a security boundary. Downgrade does
    # not recreate credentials or a route-compatible table.
    pass
