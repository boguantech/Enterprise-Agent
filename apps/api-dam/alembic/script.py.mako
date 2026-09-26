"""
Alembic script template (auto-generated).
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "${revision}"
down_revision = "${down_revision | n, ''}"
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
