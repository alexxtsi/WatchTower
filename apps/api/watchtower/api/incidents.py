from typing import Annotated

from fastapi import APIRouter, Depends

from watchtower.dependencies import get_current_session
from watchtower.database import engine
from watchtower.repositories.incidents import SqlIncidentRepository
from watchtower.schemas import IncidentResponse


router = APIRouter(prefix="/api/v1/incidents", tags=["Incidents"])
Session = Annotated[dict, Depends(get_current_session)]


def repository() -> SqlIncidentRepository:
    return SqlIncidentRepository(engine)


@router.get("")
def list_incidents(session: Session) -> dict:
    repo = repository()
    return {
        "active_count": repo.active_count(),
        "incidents": repo.list(),
    }


@router.get("/active")
def active_incidents(session: Session) -> list[IncidentResponse]:
    return repository().list(status="active")


@router.get("/history")
def incident_history(session: Session) -> list[IncidentResponse]:
    return repository().list(status="resolved")
