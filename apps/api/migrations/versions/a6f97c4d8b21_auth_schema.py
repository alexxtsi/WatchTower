"""Add authentication tables.

Revision ID: a6f97c4d8b21
Revises: 97903fb31921
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a6f97c4d8b21"
down_revision: Union[str, Sequence[str], None] = "97903fb31921"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.CheckConstraint("username ~ '[^[:space:]]'", name="user_username_not_blank"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "auth_sessions",
        sa.Column("token_digest", sa.LargeBinary(32), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("expires_at > created_at", name="auth_session_expiry"),
        sa.CheckConstraint("octet_length(token_digest) = 32", name="auth_session_digest_length"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("token_digest"),
    )


def downgrade() -> None:
    op.drop_table("auth_sessions")
    op.drop_table("users")
