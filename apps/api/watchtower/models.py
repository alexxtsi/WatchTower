from sqlalchemy import (
    Boolean, CheckConstraint, Column, Uuid, DateTime, Float, ForeignKey, Index, Integer,
    LargeBinary, MetaData, String, Table,
)



metadata = MetaData()
monitors = Table(
    "monitors", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(100), nullable=False),
    Column("url", String(2083), nullable=False),
    Column("interval_seconds", Integer, nullable=False),
    Column("enabled", Boolean, nullable=False),
    Column("status", String, nullable=False, default="pending"),
    Column("last_checked_at", DateTime(timezone=True)),
    CheckConstraint("length(trim(name)) > 0", name="monitor_name"),
    CheckConstraint("interval_seconds BETWEEN 10 AND 3600", name="monitor_interval"),
    CheckConstraint("status IN ('pending', 'up', 'down')", name="monitor_status"),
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
<<<<<<< HEAD
    Column("expires_at", DateTime(timezone=True), nullable=False),
=======
    Column("last_activity_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("csrf_token", String(64), nullable=True),
>>>>>>> origin/main
    CheckConstraint("expires_at > created_at", name="auth_session_expiry"),
    CheckConstraint("octet_length(token_digest) = 32", name="auth_session_digest_length"),
)
