"""Contract step for the PI/Memory migration.

The old assistant_memories table is removed only after the operator has
explicitly emptied it. Implicit data loss during startup is forbidden.
"""

from alembic import op
import sqlalchemy as sa


revision = "assistant2_pi_memory_contract"
down_revision = "assistant1_pi_memory_expand"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "assistant_memories" not in inspector.get_table_names():
        return
    count = bind.execute(sa.text("SELECT COUNT(*) FROM assistant_memories")).scalar_one()
    if count:
        raise RuntimeError(
            "assistant_memories is not empty; run the explicit memory cleanup CLI before contract migration"
        )
    bind.execute(sa.text("DROP TABLE assistant_memories"))


def downgrade() -> None:
    # The retired table is intentionally not recreated; old data is not
    # recoverable after the explicit cleanup boundary.
    pass

