"""Remove the obsolete DAM password projection."""

from alembic import op
import sqlalchemy as sa

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("users", "hashed_password", schema="dam")


def downgrade() -> None:
    # Passwords are deliberately not recoverable from the Content-owned
    # identity.  A forward fix must recreate the nullable compatibility
    # column without pretending that it contains a usable credential.
    op.add_column(
        "users",
        sa.Column("hashed_password", sa.String(255), nullable=True),
        schema="dam",
    )
