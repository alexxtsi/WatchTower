from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from watchtower.config import get_telegram_config
from watchtower.database import engine
from watchtower.dependencies import get_current_session, require_csrf
from watchtower.repositories.notifications import SqlNotificationRepository
from watchtower.schemas import NotificationResponse


router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])
Session = Annotated[dict, Depends(get_current_session)]
CsrfSession = Annotated[dict, Depends(require_csrf)]


def repository() -> SqlNotificationRepository:
    return SqlNotificationRepository(engine)


@router.get("")
def notification_history(session: Session) -> dict:
    config = get_telegram_config()
    return {
        "configured": config.configured,
        "notifications": repository().list(),
    }


@router.post("/test", status_code=202)
def send_test_notification(session: CsrfSession) -> NotificationResponse:
    config = get_telegram_config()
    if not config.configured:
        raise HTTPException(status_code=409, detail="Telegram is not configured")
    return repository().create_test("WatchTower Telegram test notification")
