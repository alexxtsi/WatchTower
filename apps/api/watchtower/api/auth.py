from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from watchtower.config import get_auth_config
from watchtower.dependencies import get_auth_service, get_current_session, require_csrf
from watchtower.security.passwords import MAX_PASSWORD_LENGTH
from watchtower.services.auth_service import (
    ABSOLUTE_SESSION_LIFETIME,
    LOGIN_WINDOW,
    AuthService,
    LoginRateLimitedError,
)


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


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
    try:
        parsed = urlsplit(referer)
    except ValueError:
        return False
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

    try:
        result = service.login(payload.username, payload.password.get_secret_value())
    except LoginRateLimitedError:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again shortly.",
            headers={"Retry-After": str(int(LOGIN_WINDOW.total_seconds()))},
        ) from None
    if result is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    config = get_auth_config()
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        key=config.session_cookie_name,
        value=result["session_token"],
        max_age=int(ABSOLUTE_SESSION_LIFETIME.total_seconds()),
        path="/",
        secure=config.session_secure,
        httponly=True,
        samesite="lax",
    )
    return AuthResponse(username=result["username"], csrf_token=result["csrf_token"])


@router.get("/session", response_model=AuthResponse)
def session(
    response: Response,
    current: Annotated[dict, Depends(get_current_session)],
) -> AuthResponse:
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(
        username=current["username"],
        csrf_token=current["csrf_token"],
    )


@router.post("/logout")
def logout(
    response: Response,
    current: Annotated[dict, Depends(require_csrf)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, str]:
    service.revoke_session(current["session_token"])
    config = get_auth_config()
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(
        key=config.session_cookie_name,
        path="/",
        secure=config.session_secure,
        httponly=True,
        samesite="lax",
    )
    return {"detail": "Logged out"}
