"""Persist pause timestamps for monitors."""

from alembic import op
import sqlalchemy as sa


revision = "f5b6c7d8e901"
down_revision = "de821acfa202"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("monitors", sa.Column("paused_at", sa.DateTime(timezone=True)))
    op.execute(
        "UPDATE monitors SET paused_at = now(), next_due_at = NULL "
        "WHERE enabled = FALSE"
    )


def downgrade() -> None:
    op.drop_column("monitors", "paused_at")
