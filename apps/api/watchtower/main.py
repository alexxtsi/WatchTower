from fastapi import FastAPI

from watchtower.api import health, monitors
from watchtower.repositories.base import MonitorRepository
from watchtower.repositories.in_memory import InMemoryMonitorRepository
from watchtower.services.monitor_service import MonitorService


def create_app(
    repository: MonitorRepository | None = None
) -> FastAPI:

    app = FastAPI(
        title="WatchTower API",
        version="0.1.0",
        description="Universal digital monitoring platform"
    )

    if repository is None:
        repository = InMemoryMonitorRepository()

    app.state.monitor_service = MonitorService(repository)

    app.include_router(health.router)
    app.include_router(monitors.router)

    return app


app = create_app()