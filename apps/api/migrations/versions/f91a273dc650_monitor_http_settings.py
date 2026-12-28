"""Add HTTP monitor settings without changing existing check semantics."""
from alembic import op
import sqlalchemy as sa


revision = "f91a273dc650"
down_revision = "e5b8f2a1c903"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("monitors", sa.Column("description", sa.String(1000), nullable=False, server_default=""))
    op.add_column("monitors", sa.Column("method", sa.String(4), nullable=False, server_default="GET"))
    op.add_column("monitors", sa.Column("timeout_seconds", sa.Integer(), nullable=False, server_default="3"))
    op.add_column("monitors", sa.Column("expected_status_code", sa.Integer()))
    op.add_column("monitors", sa.Column("last_elapsed_ms", sa.Float()))
    op.create_check_constraint("monitor_method", "monitors", "method IN ('GET', 'HEAD')")
    op.create_check_constraint("monitor_timeout", "monitors", "timeout_seconds BETWEEN 1 AND 30")
    op.create_check_constraint("monitor_expected_status", "monitors", "expected_status_code BETWEEN 100 AND 599")
    op.execute("""
        UPDATE monitors m SET last_elapsed_ms = (
            SELECT elapsed_ms FROM monitor_checks c WHERE c.monitor_id = m.id
            AND c.checked_at = m.last_checked_at AND c.url = m.url ORDER BY c.id DESC LIMIT 1
        ) WHERE m.last_checked_at IS NOT NULL
    """)


def downgrade():
    for name in ("last_elapsed_ms", "expected_status_code", "timeout_seconds", "method", "description"):
        op.drop_column("monitors", name)
