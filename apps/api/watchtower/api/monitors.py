from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from watchtower.schemas import (
    MonitorCreate,
    MonitorResponse,
    MonitorCheckResponse,
)
from watchtower.services.monitor_service import (
    MonitorService,
    TargetNotAllowedError,
)
from watchtower.dependencies import get_monitor_service

router = APIRouter(
    prefix="/api/v1/monitors",
    tags=["Monitors"]
)


@router.post(
    "",
    response_model=MonitorResponse,
    status_code=status.HTTP_201_CREATED
)
def create_monitor(
    monitor: MonitorCreate,
     service: Annotated[
        MonitorService,
        Depends(get_monitor_service)
    ]):
    return service.create_monitor(monitor)

@router.post(
    "/{monitor_id}/check",
    response_model=MonitorCheckResponse
)
def run_monitor_check(
    monitor_id: int,
    service: Annotated[
        MonitorService,
        Depends(get_monitor_service)
    ]
):
    """Run a health check for an existing monitor."""

    try:
        result = service.run_check(monitor_id)

    except TargetNotAllowedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Monitoring target is not allowed"
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found"
        )

    return result

@router.get(
    "",
    response_model=list[MonitorResponse]
)
def get_monitors(
    service: Annotated[
        MonitorService,
        Depends(get_monitor_service)
    ]
):
    return service.get_monitors()

@router.get(
    "/{monitor_id}",
    response_model=MonitorResponse
)
def get_monitor(
    monitor_id: int,
    service: Annotated[
        MonitorService,
        Depends(get_monitor_service)
    ]
):
    monitor = service.get_monitor(monitor_id)

    if monitor is None:
        raise HTTPException(
            status_code=404,
            detail="Monitor not found"
        )

    return monitor
