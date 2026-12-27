from datetime import datetime, timezone
import hmac
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from watchtower.config import get_auth_config
from watchtower.services.auth_service import AuthService
from watchtower.services.monitor_service import MonitorService


def get_monitor_service(request: Request) -> MonitorService:
    return request.app.state.monitor_service


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


def get_current_session(request: Request) -> dict:
    config = get_auth_config()
    token = request.cookies.get(config.session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="Session unavailable")

    resolved = get_auth_service(request).resolve_session(
        token, datetime.now(timezone.utc)
    )
    if resolved is None:
        raise HTTPException(status_code=401, detail="Session unavailable")
    return {**resolved, "session_token": token}


def require_csrf(
    current_session: Annotated[dict, Depends(get_current_session)],
    x_csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> dict:
    if not x_csrf_token:
        raise HTTPException(status_code=403, detail="CSRF validation failed")
    if not hmac.compare_digest(x_csrf_token, current_session["csrf_token"]):
        raise HTTPException(status_code=403, detail="CSRF validation failed")
    return current_session
