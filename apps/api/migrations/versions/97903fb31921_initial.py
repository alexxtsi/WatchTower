"""initial

Revision ID: 97903fb31921
Revises:
Create Date: 2026-12-21 20:39:32.695423

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '97903fb31921'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('monitors',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('url', sa.String(length=2083), nullable=False),
        sa.Column('interval_seconds', sa.Integer(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('last_checked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'up', 'down')", name='monitor_status'),
        sa.CheckConstraint('interval_seconds BETWEEN 10 AND 3600', name='monitor_interval'),
        sa.CheckConstraint('length(trim(name)) > 0', name='monitor_name'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('monitor_checks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('execution_id', sa.Uuid(), nullable=False),
        sa.Column('monitor_id', sa.Integer(), nullable=False),
        sa.Column('url', sa.String(length=2083), nullable=False),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('healthy', sa.Boolean(), nullable=False),
        sa.Column('status_code', sa.Integer(), nullable=True),
        sa.Column('elapsed_ms', sa.Float(), nullable=False),
        sa.Column('error', sa.String(), nullable=True),
        sa.CheckConstraint('elapsed_ms >= 0', name='check_duration'),
        sa.ForeignKeyConstraint(['monitor_id'], ['monitors.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('execution_id')
    )
    op.create_index('ix_monitor_history', 'monitor_checks', ['monitor_id', 'checked_at', 'id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_monitor_history', table_name='monitor_checks')
    op.drop_table('monitor_checks')
    op.drop_table('monitors')
