"""Persist monitor cadence and scheduled execution claims."""

from alembic import op
import sqlalchemy as sa

revision = "de821acfa202"
down_revision = "b2c4e71d9a12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("monitors", sa.Column("next_due_at", sa.DateTime(timezone=True)))
    op.execute("UPDATE monitors SET next_due_at = now() + interval_seconds * interval '1 second' WHERE enabled")
    op.create_index("ix_monitor_due", "monitors", ["next_due_at", "id"],
                    postgresql_where=sa.text("enabled"))
    op.create_table(
        "scheduled_executions",
        sa.Column("execution_id", sa.Uuid(), primary_key=True),
        sa.Column("monitor_id", sa.Integer(), sa.ForeignKey("monitors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.UniqueConstraint("monitor_id", "scheduled_at", name="uq_monitor_slot"),
        sa.CheckConstraint("state IN ('running', 'completed', 'failed', 'cancelled', 'interrupted')",
                           name="scheduled_state"),
        sa.CheckConstraint("attempt >= 1", name="scheduled_attempt"),
    )
    op.create_index("ix_monitor_running", "scheduled_executions", ["monitor_id"], unique=True,
                    postgresql_where=sa.text("state = 'running'"))


def downgrade() -> None:
    op.drop_table("scheduled_executions")
    op.drop_index("ix_monitor_due", table_name="monitors")
    op.drop_column("monitors", "next_due_at")
