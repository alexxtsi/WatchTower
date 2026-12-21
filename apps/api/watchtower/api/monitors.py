from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from watchtower.dependencies import get_monitor_service
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse
from watchtower.services.monitor_service import MonitorService, TargetNotAllowedError


router = APIRouter(prefix="/api/v1/monitors", tags=["Monitors"])
Service = Annotated[MonitorService, Depends(get_monitor_service)]


def not_found():
    return HTTPException(status_code=404, detail="Monitor not found")


@router.post("", status_code=201)
def create_monitor(monitor: MonitorCreate, service: Service) -> MonitorResponse:
    return service.create_monitor(monitor)


@router.get("")
def get_monitors(service: Service) -> list[MonitorResponse]:
    return service.get_monitors()


@router.get("/{monitor_id}")
def get_monitor(monitor_id: int, service: Service) -> MonitorResponse:
    monitor = service.get_monitor(monitor_id)
    if monitor is None:
        raise not_found()
    return monitor


@router.put("/{monitor_id}")
def update_monitor(monitor_id: int, monitor: MonitorCreate, service: Service) -> MonitorResponse:
    updated = service.update_monitor(monitor_id, monitor)
    if updated is None:
        raise not_found()
    return updated


@router.delete("/{monitor_id}", status_code=204)
def delete_monitor(monitor_id: int, service: Service):
    if not service.delete_monitor(monitor_id):
        raise not_found()


@router.post("/{monitor_id}/check")
def run_monitor_check(monitor_id: int, service: Service) -> MonitorCheckResponse:
    try:
        result = service.run_check(monitor_id)
    except TargetNotAllowedError as exc:
        raise HTTPException(status_code=403, detail="Monitoring target is not allowed") from exc
    if result is None:
        raise not_found()
    return result


@router.get("/{monitor_id}/history")
def history(monitor_id: int, service: Service,
            limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[MonitorCheckResponse]:
    results = service.history(monitor_id, limit)
    if results is None:
        raise not_found()
    return results
