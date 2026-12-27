import hmac
from datetime import datetime, timezone
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel

from watchtower.config import get_auth_config
from watchtower.dependencies import get_auth_service
from watchtower.services.auth_service import AuthService


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthResponse(BaseModel):
    username: str
    csrf_token: str


def _trusted_origin(request: Request) -> bool:
    config = get_auth_config()
    if not config.trusted_origins:
        return False
    origin = request.headers.get("origin")
    if origin:
        return origin.rstrip("/") in config.trusted_origins
    referer = request.headers.get("referer")
    if not referer:
        return False
    parsed = urlsplit(referer)
    referer_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    return referer_origin in config.trusted_origins


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    if not _trusted_origin(request):
        raise HTTPException(status_code=403, detail="Untrusted origin")

    result = service.login(payload.username, payload.password)
    if result is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    config = get_auth_config()
    response.set_cookie(
        key=config.session_cookie_name,
        value=result["session_token"],
        max_age=24 * 60 * 60,
        expires=24 * 60 * 60,
        path="/",
        secure=config.session_secure,
        httponly=True,
        samesite="lax",
    )
    return AuthResponse(username=result["username"], csrf_token=result["csrf_token"])


@router.get("/session", response_model=AuthResponse)
def session(
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    config = get_auth_config()
    token = request.cookies.get(config.session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="Session unavailable")

    resolved = service.resolve_session(token, datetime.now(timezone.utc))
    if resolved is None:
        raise HTTPException(status_code=401, detail="Session unavailable")

    return AuthResponse(
        username=resolved["username"],
        csrf_token=resolved["csrf_token"],
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> dict[str, str]:
    config = get_auth_config()
    token = request.cookies.get(config.session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="Session unavailable")

    resolved = service.resolve_session(token, datetime.now(timezone.utc))
    if resolved is None:
        raise HTTPException(status_code=401, detail="Session unavailable")
    if not csrf_token or not hmac.compare_digest(
        csrf_token, resolved["csrf_token"]
    ):
        raise HTTPException(status_code=403, detail="CSRF validation failed")

    service.revoke_session(token)
    response.delete_cookie(
        key=config.session_cookie_name,
        path="/",
        secure=config.session_secure,
        httponly=True,
        samesite="lax",
    )
    return {"detail": "Logged out"}
