from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from watchtower.database import get_db

from time import sleep

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness():
    return {"status": "ok"}

@router.get("/ready")
def readiness(db: Annotated[Session, Depends(get_db)]):
    try:
        db.execute(
            text(
                "SELECT 1 "
                "FROM ("
                "SELECT id FROM monitors "
                "UNION ALL SELECT id FROM monitor_checks"
                ") AS monitored_tables "
                "LIMIT 0"
            )
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        ) from exc

    return {"status": "ready"}

@router.get("/slow")
def slow():
    sleep(10)