from typing import Annotated

from fastapi import Depends, HTTPException, APIRouter
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from watchtower.database import get_db

router = APIRouter(
    prefix="/health",
    tags=["Health"]
)


@router.get("/live")
def liveness():
    return {"status": "ok"}

@router.get("/ready")
def readiness(
    db: Annotated[Session, Depends(get_db)]
):
    try:
        db.execute(text("SELECT 1"))

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        ) from exc

    return {"status": "ready"}