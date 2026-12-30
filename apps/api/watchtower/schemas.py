from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4
from watchtower.security.targets import origin_for

from pydantic import AnyUrl, BaseModel, ConfigDict, Field, StringConstraints, UrlConstraints, field_serializer, field_validator


TargetUrl = Annotated[
    AnyUrl, UrlConstraints(allowed_schemes=["http", "https", "tcp"], host_required=True, max_length=2083)
]


class MonitorCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    url: TargetUrl
    description: str = Field(default="", max_length=1000)
    method: Literal["GET", "HEAD"] = "GET"
    timeout_seconds: int = Field(default=3, ge=1, le=30)
    expected_status_code: int | None = Field(default=None, ge=100, le=599)
    interval_seconds: int = Field(default=60, ge=10, le=3600)
    enabled: bool = True
    failure_threshold: int = Field(default=3, ge=1, le=100)

    @field_validator("url")
    @classmethod
    def validate_target(cls, url):
        if url.username or url.password:
            raise ValueError("Credentials are not allowed")
        if url.scheme == "tcp" and (
            not url.port or url.path or url.query is not None or url.fragment is not None
        ):
            raise ValueError("Use tcp://host:port")
        return url


class MonitorInput(MonitorCreate):
    @field_validator("url", mode="before")
    @classmethod
    def unambiguous_authority(cls, value):
        # Inspect the raw authority before the URL library canonicalizes numeric aliases or backslashes.
        if isinstance(value, str) and not value.lower().startswith("tcp:"):
            if "\\" in value or any(ord(c) <= 32 or ord(c) == 127 for c in value):
                raise ValueError("Invalid target")
            origin_for(value.split("?", 1)[0].split("#", 1)[0])
        return value


class MonitorState(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool


def display_url(url: str) -> str:
    # Legacy targets may contain secret query parameters or fragments.
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc.split("@")[-1], parts.path,
                       "redacted" if parts.query else "", "redacted" if parts.fragment else ""))


class MonitorResponse(MonitorCreate):
    requires_review: bool = False
    policy_blocked: str | None = None
    id: int
    status: Literal["pending", "up", "down"] = "pending"
    consecutive_failures: int = 0
    last_checked_at: datetime | None = None
    last_elapsed_ms: float | None = None
    next_due_at: datetime | None = None
    paused_at: datetime | None = None
    failure_threshold: int = Field(default=3, ge=1, le=100)

    @field_serializer("url", when_used="json")
    def public_url(self, value: AnyUrl) -> str:
        return display_url(str(value))


class IncidentResponse(BaseModel):
    id: int
    monitor_id: int
    monitor_name: str
    status: Literal["active", "resolved"]
    opened_at: datetime
    recovered_at: datetime | None = None
    threshold: int
    failure_reason: str | None = None
    opening_execution_id: UUID | None = None
    recovery_execution_id: UUID | None = None
    duration_seconds: float | None = None


class NotificationResponse(BaseModel):
    id: int
    incident_id: int | None = None
    monitor_id: int | None = None
    monitor_name: str | None = None
    event: Literal["incident_opened", "incident_resolved", "test"]
    status: Literal["pending", "sent", "failed"]
    attempt_count: int
    created_at: datetime
    sent_at: datetime | None = None
    last_attempt_at: datetime | None = None
    sanitized_error: str | None = None


class MonitorCheckResponse(BaseModel):
    scheduled_at: datetime | None = None
    execution_id: UUID = Field(default_factory=uuid4)
    monitor_id: int
    url: str
    checked_at: datetime
    healthy: bool
    status_code: int | None
    elapsed_ms: float
    error: str | None

    @field_serializer("url", when_used="json")
    def public_url(self, value: str) -> str:
        return display_url(value)
