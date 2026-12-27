"""Add persisted Telegram notification deliveries."""

from alembic import op
import sqlalchemy as sa


revision = "d2f7a8b9c104"
down_revision = "c8e3a9f2d401"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("transition_key", sa.String(length=128), nullable=False),
        sa.Column("incident_id", sa.Integer(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True),
        sa.Column("monitor_id", sa.Integer(), sa.ForeignKey("monitors.id", ondelete="CASCADE"), nullable=True),
        sa.Column("event", sa.String(), nullable=False),
        sa.Column("message", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("sanitized_error", sa.String()),
        sa.CheckConstraint("event IN ('incident_opened', 'incident_resolved', 'test')", name="notification_event"),
        sa.CheckConstraint("status IN ('pending', 'sent', 'failed')", name="notification_status"),
        sa.CheckConstraint("attempt_count >= 0", name="notification_attempt_count"),
        sa.UniqueConstraint("transition_key", name="notification_transition_unique"),
    )


def downgrade() -> None:
    op.drop_table("notification_deliveries")
