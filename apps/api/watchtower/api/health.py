from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from watchtower.database import get_db


router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness():
    return {"status": "ok"}


@router.get("/ready")
def readiness(db: Annotated[Session, Depends(get_db)]):
    # Verify both tables are accessible without scanning monitoring data.
    db.execute(text("SELECT id FROM monitors UNION ALL SELECT id FROM monitor_checks LIMIT 0"))
    return {"status": "ready"}
