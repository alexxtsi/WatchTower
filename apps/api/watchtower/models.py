from sqlalchemy import (
    Boolean, CheckConstraint, Column, Uuid, DateTime, Float, ForeignKey, Index, Integer,
    LargeBinary, MetaData, String, Table, UniqueConstraint, text,
)



metadata = MetaData()
monitors = Table(
    "monitors", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(100), nullable=False),
    Column("url", String(2083), nullable=False),
    Column("description", String(1000), nullable=False, server_default=""),
    Column("method", String(4), nullable=False, server_default="GET"),
    Column("timeout_seconds", Integer, nullable=False, server_default="3"),
    Column("expected_status_code", Integer),
    Column("last_elapsed_ms", Float),
    CheckConstraint("method IN ('GET', 'HEAD')", name="monitor_method"),
    CheckConstraint("timeout_seconds BETWEEN 1 AND 30", name="monitor_timeout"),
    CheckConstraint("expected_status_code BETWEEN 100 AND 599", name="monitor_expected_status"),
    Column("interval_seconds", Integer, nullable=False),
    Column("enabled", Boolean, nullable=False),
    Column("status", String, nullable=False, default="pending"),
    Column("last_checked_at", DateTime(timezone=True)),
    Column("next_due_at", DateTime(timezone=True)),
    Column("paused_at", DateTime(timezone=True)),
    Column("failure_threshold", Integer, nullable=False, default=3),
    Column("consecutive_failures", Integer, nullable=False, default=0),
    Index("ix_monitor_due", "next_due_at", "id", postgresql_where=text("enabled")),
    CheckConstraint("length(trim(name)) > 0", name="monitor_name"),
    CheckConstraint("interval_seconds BETWEEN 10 AND 3600", name="monitor_interval"),
    CheckConstraint("status IN ('pending', 'up', 'down')", name="monitor_status"),
    CheckConstraint("failure_threshold BETWEEN 1 AND 100", name="monitor_failure_threshold"),
    CheckConstraint("consecutive_failures >= 0", name="monitor_consecutive_failures"),
)
checks = Table(
    "monitor_checks", metadata,
    Column("id", Integer, primary_key=True),
    Column("execution_id", Uuid, nullable=False, unique=True),
    Column("monitor_id", ForeignKey("monitors.id", ondelete="CASCADE"), nullable=False),
    Column("url", String(2083), nullable=False),
    Column("checked_at", DateTime(timezone=True), nullable=False),
    Column("healthy", Boolean, nullable=False),
    Column("status_code", Integer),
    Column("elapsed_ms", Float, nullable=False),
    Column("error", String),
    CheckConstraint("elapsed_ms >= 0", name="check_duration"),
    Index("ix_monitor_history", "monitor_id", "checked_at", "id"),
)
incidents = Table(
    "incidents", metadata,
    Column("id", Integer, primary_key=True),
    Column("monitor_id", ForeignKey("monitors.id", ondelete="CASCADE"), nullable=False),
    Column("status", String, nullable=False),
    Column("opened_at", DateTime(timezone=True), nullable=False),
    Column("recovered_at", DateTime(timezone=True)),
    Column("threshold", Integer, nullable=False),
    Column("opening_execution_id", Uuid, ForeignKey("monitor_checks.execution_id", ondelete="SET NULL")),
    Column("recovery_execution_id", Uuid, ForeignKey("monitor_checks.execution_id", ondelete="SET NULL")),
    Column("failure_reason", String),
    CheckConstraint("status IN ('active', 'resolved')", name="incident_status"),
    CheckConstraint("threshold BETWEEN 1 AND 100", name="incident_threshold"),
    Index("ix_active_incident", "monitor_id", unique=True,
          postgresql_where=text("status = 'active'")),
    Index("ix_incident_history", "monitor_id", "opened_at", "id"),
)
notification_deliveries = Table(
    "notification_deliveries", metadata,
    Column("id", Integer, primary_key=True),
    Column("transition_key", String(128), nullable=False),
    Column("incident_id", ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True),
    Column("monitor_id", ForeignKey("monitors.id", ondelete="CASCADE"), nullable=True),
    Column("event", String, nullable=False),
    Column("message", String, nullable=False),
    Column("status", String, nullable=False),
    Column("attempt_count", Integer, nullable=False, default=0),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("sent_at", DateTime(timezone=True)),
    Column("last_attempt_at", DateTime(timezone=True)),
    Column("sanitized_error", String),
    CheckConstraint("event IN ('incident_opened', 'incident_resolved', 'test')", name="notification_event"),
    CheckConstraint("status IN ('pending', 'sent', 'failed')", name="notification_status"),
    CheckConstraint("attempt_count >= 0", name="notification_attempt_count"),
    UniqueConstraint("transition_key", name="notification_transition_unique"),
)

incident_failures = Table(
    "incident_failures", metadata,
    Column("incident_id", ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True),
    Column("execution_id", Uuid, ForeignKey("monitor_checks.execution_id", ondelete="CASCADE"), primary_key=True),
)

scheduled_executions = Table(
    "scheduled_executions", metadata,
    Column("execution_id", Uuid, primary_key=True),
    Column("monitor_id", ForeignKey("monitors.id", ondelete="CASCADE"), nullable=False),
    Column("scheduled_at", DateTime(timezone=True), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("attempt", Integer, nullable=False),
    Column("state", String, nullable=False),
    UniqueConstraint("monitor_id", "scheduled_at", name="uq_monitor_slot"),
    Index("ix_monitor_running", "monitor_id", unique=True,
          postgresql_where=text("state = 'running'")),
    CheckConstraint("state IN ('running', 'completed', 'failed', 'cancelled', 'interrupted')",
                    name="scheduled_state"),
    CheckConstraint("attempt >= 1", name="scheduled_attempt"),
)
users = Table(
    "users", metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String, nullable=False, unique=True),
    Column("password_hash", String, nullable=False),
    CheckConstraint("username ~ '[^[:space:]]'", name="user_username_not_blank"),
)
auth_sessions = Table(
    "auth_sessions", metadata,
    Column("token_digest", LargeBinary(32), primary_key=True, nullable=False),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("last_activity_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("csrf_token", String(64), nullable=True),
    CheckConstraint("expires_at > created_at", name="auth_session_expiry"),
    CheckConstraint("octet_length(token_digest) = 32", name="auth_session_digest_length"),
)

auth_login_window = Table(
    "auth_login_window", metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("attempts", Integer, nullable=False),
    CheckConstraint("id = 1", name="auth_login_window_singleton"),
    CheckConstraint("attempts > 0", name="auth_login_window_attempts"),
)
