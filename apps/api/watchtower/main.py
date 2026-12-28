from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from watchtower.api import auth, health, incidents, monitors, notifications
from watchtower.repositories.base import MonitorRepository
from watchtower.database import engine
from watchtower.repositories.auth import SqlAuthRepository
from watchtower.repositories.sql import SqlMonitorRepository
from watchtower.services.auth_service import AuthService
from watchtower.services.monitor_service import MonitorService, TargetNotAllowedError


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
    app.state.auth_service = AuthService(SqlAuthRepository(engine))

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    @app.exception_handler(TargetNotAllowedError)
    async def target_error(request, exc):
        return JSONResponse(status_code=403, content={"detail": "Monitoring target is not allowed"})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        if request.scope.get("endpoint") is auth.login:
            return JSONResponse(
                status_code=422,
                content={"detail": "Invalid login request"},
                headers={"Cache-Control": "no-store"},
            )
        if request.scope.get("endpoint") in (monitors.create_monitor, monitors.update_monitor, monitors.set_monitor_state):
            # Pydantic's default validation response includes the submitted input.
            fields = {"name", "url", "interval_seconds", "method", "timeout_seconds",
                      "expected_status_code", "description", "enabled", "failure_threshold"}
            details = []
            for error in exc.errors():
                field = error["loc"][-1]
                location = ["body", field] if field in fields else ["body"]
                details.append({"loc": location, "msg": "Invalid value"})
            return JSONResponse(status_code=422, content={"detail": details})
        return await request_validation_exception_handler(request, exc)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(monitors.router)
    app.include_router(incidents.router)
    app.include_router(notifications.router)

    return app


app = create_app()
