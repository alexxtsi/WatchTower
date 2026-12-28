"""Persist the single-administrator login rate limit."""

from alembic import op
import sqlalchemy as sa


revision = "e5b8f2a1c903"
down_revision = "d2f7a8b9c104"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_login_window",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.CheckConstraint("id = 1", name="auth_login_window_singleton"),
        sa.CheckConstraint("attempts > 0", name="auth_login_window_attempts"),
    )


def downgrade() -> None:
    op.drop_table("auth_login_window")
