from fastapi import APIRouter, status

from watchtower.schemas import MonitorCreate, MonitorResponse
from watchtower.services.monitor_service import MonitorService
from typing import Annotated
from fastapi import Depends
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