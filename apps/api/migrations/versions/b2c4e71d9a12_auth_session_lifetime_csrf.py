"""Add session inactivity and CSRF fields.

Revision ID: b2c4e71d9a12
Revises: a6f97c4d8b21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c4e71d9a12"
down_revision: Union[str, Sequence[str], None] = "a6f97c4d8b21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "auth_sessions",
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "auth_sessions",
        sa.Column("csrf_token", sa.String(length=64), nullable=True),
    )
    op.execute(
        "UPDATE auth_sessions "
        "SET last_activity_at = created_at "
        "WHERE last_activity_at IS NULL"
    )
    op.alter_column("auth_sessions", "last_activity_at", nullable=False)


def downgrade() -> None:
    op.drop_column("auth_sessions", "csrf_token")
    op.drop_column("auth_sessions", "last_activity_at")
