from datetime import datetime, timezone
import hmac

from fastapi import Header, HTTPException, Request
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
    request: Request,
    current_session: dict,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> dict:
    if not x_csrf_token:
        raise HTTPException(status_code=403, detail="CSRF validation failed")
    if not hmac.compare_digest(x_csrf_token, current_session["csrf_token"]):
        raise HTTPException(status_code=403, detail="CSRF validation failed")
    return current_session
