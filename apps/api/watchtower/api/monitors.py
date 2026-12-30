from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from watchtower.dependencies import get_current_session, get_monitor_service, require_csrf
from watchtower.schemas import MonitorCheckResponse, MonitorInput, MonitorResponse, MonitorState
from watchtower.services.monitor_service import (
    MonitorPausedError,
    MonitorService,
)


router = APIRouter(prefix="/api/v1/monitors", tags=["Monitors"])
Service = Annotated[MonitorService, Depends(get_monitor_service)]
Session = Annotated[dict, Depends(get_current_session)]
CsrfSession = Annotated[dict, Depends(require_csrf)]


def not_found():
    return HTTPException(status_code=404, detail="Monitor not found")


@router.post("", status_code=201)
def create_monitor(monitor: MonitorInput, service: Service, session: CsrfSession) -> MonitorResponse:
    return service.create_monitor(monitor, principal=session["username"])


@router.get("")
def get_monitors(service: Service, session: Session) -> list[MonitorResponse]:
    return service.get_monitors()


@router.get("/{monitor_id}")
def get_monitor(monitor_id: int, service: Service, session: Session) -> MonitorResponse:
    monitor = service.get_monitor(monitor_id)
    if monitor is None:
        raise not_found()
    return monitor


@router.put("/{monitor_id}")
def update_monitor(
    monitor_id: int,
    monitor: MonitorInput,
    service: Service,
    session: CsrfSession,
) -> MonitorResponse:
    updated = service.update_monitor(monitor_id, monitor, principal=session["username"])
    if updated is None:
        raise not_found()
    return updated


@router.delete("/{monitor_id}", status_code=204)
def delete_monitor(monitor_id: int, service: Service, session: CsrfSession):
    if not service.delete_monitor(monitor_id):
        raise not_found()


@router.patch("/{monitor_id}")
def set_monitor_state(monitor_id: int, state: MonitorState, service: Service, session: CsrfSession) -> MonitorResponse:
    updated = service.update_monitor(monitor_id, state)
    if updated is None:
        raise not_found()
    return updated


@router.post("/{monitor_id}/check")
def run_monitor_check(
    monitor_id: int,
    service: Service,
    session: CsrfSession,
) -> MonitorCheckResponse:
    try:
        result = service.run_check(monitor_id, principal=session["username"])
    except MonitorPausedError as exc:
        raise HTTPException(status_code=409, detail="Monitor is paused") from exc
    if result is None:
        raise not_found()
    return result


@router.get("/{monitor_id}/history")
def history(monitor_id: int, service: Service, session: Session,
            limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[MonitorCheckResponse]:
    results = service.history(monitor_id, limit)
    if results is None:
        raise not_found()
    return results
