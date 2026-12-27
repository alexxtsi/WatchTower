"""Add incident policy and incident history."""

from alembic import op
import sqlalchemy as sa


revision = "c8e3a9f2d401"
down_revision = "f5b6c7d8e901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("monitors", sa.Column("failure_threshold", sa.Integer(), nullable=True))
    op.add_column("monitors", sa.Column("consecutive_failures", sa.Integer(), nullable=True))
    op.execute("UPDATE monitors SET failure_threshold = 3, consecutive_failures = 0")
    op.alter_column("monitors", "failure_threshold", nullable=False)
    op.alter_column("monitors", "consecutive_failures", nullable=False)
    op.create_check_constraint("monitor_failure_threshold", "monitors", "failure_threshold BETWEEN 1 AND 100")
    op.create_check_constraint("monitor_consecutive_failures", "monitors", "consecutive_failures >= 0")

    op.create_table(
        "incidents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("monitor_id", sa.Integer(), sa.ForeignKey("monitors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recovered_at", sa.DateTime(timezone=True)),
        sa.Column("threshold", sa.Integer(), nullable=False),
        sa.Column("opening_execution_id", sa.Uuid(), nullable=True),
        sa.Column("recovery_execution_id", sa.Uuid(), nullable=True),
        sa.Column("failure_reason", sa.String()),
        sa.CheckConstraint("status IN ('active', 'resolved')", name="incident_status"),
        sa.CheckConstraint("threshold BETWEEN 1 AND 100", name="incident_threshold"),
    )
    op.create_foreign_key(
        "incident_opening_execution", "incidents", "monitor_checks",
        ["opening_execution_id"], ["execution_id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "incident_recovery_execution", "incidents", "monitor_checks",
        ["recovery_execution_id"], ["execution_id"], ondelete="SET NULL",
    )
    op.create_index("ix_active_incident", "incidents", ["monitor_id"], unique=True,
                    postgresql_where=sa.text("status = 'active'"))
    op.create_index("ix_incident_history", "incidents", ["monitor_id", "opened_at", "id"])

    op.create_table(
        "incident_failures",
        sa.Column("incident_id", sa.Integer(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("execution_id", sa.Uuid(), sa.ForeignKey("monitor_checks.execution_id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_index("ix_incident_history", table_name="incidents")
    op.drop_table("incident_failures")
    op.drop_table("incidents")
    op.drop_constraint("monitor_consecutive_failures", "monitors", type_="check")
    op.drop_constraint("monitor_failure_threshold", "monitors", type_="check")
    op.drop_column("monitors", "consecutive_failures")
    op.drop_column("monitors", "failure_threshold")
