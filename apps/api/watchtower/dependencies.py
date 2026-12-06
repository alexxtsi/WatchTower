from fastapi import Request

from watchtower.services.monitor_service import MonitorService


def get_monitor_service(request: Request) -> MonitorService:
    return request.app.state.monitor_service
