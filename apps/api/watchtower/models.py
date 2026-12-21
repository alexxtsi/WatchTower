from sqlalchemy import (
    Boolean, CheckConstraint, Column, Uuid, DateTime, Float, ForeignKey, Index, Integer, MetaData,
    String, Table,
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
