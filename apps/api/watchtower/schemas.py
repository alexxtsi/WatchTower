from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AnyUrl, BaseModel, Field, StringConstraints, UrlConstraints, field_validator


TargetUrl = Annotated[
    AnyUrl, UrlConstraints(allowed_schemes=["http", "https", "tcp"], host_required=True, max_length=2083)
]


class MonitorCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    url: TargetUrl
    interval_seconds: int = Field(default=60, ge=10, le=3600)
    enabled: bool = True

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


class MonitorResponse(MonitorCreate):
    id: int
    status: Literal["pending", "up", "down"] = "pending"
    last_checked_at: datetime | None = None
    next_due_at: datetime | None = None
    paused_at: datetime | None = None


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
