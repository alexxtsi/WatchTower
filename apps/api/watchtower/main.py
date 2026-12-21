from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from watchtower.api import health, monitors
from watchtower.repositories.base import MonitorRepository
from watchtower.database import engine
from watchtower.repositories.sql import SqlMonitorRepository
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
        repository = SqlMonitorRepository(engine)

    app.state.monitor_service = MonitorService(repository)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    app.include_router(health.router)
    app.include_router(monitors.router)

    return app


app = create_app()