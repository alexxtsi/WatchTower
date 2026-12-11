from pydantic import BaseModel, HttpUrl, Field


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: HttpUrl
    interval_seconds: int = Field(default=60, ge=10, le=3600)
    enabled: bool = True


class MonitorResponse(MonitorCreate):
    id: int
    status: str = "pending"

class MonitorCheckResponse(BaseModel):
    monitor_id: int
    healthy: bool
    status_code: int | None
    elapsed_ms: float
    error: str | None