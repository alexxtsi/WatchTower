import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AuthConfig:
    session_secure: bool
    session_cookie_name: str
    trusted_origins: tuple[str, ...]


def get_auth_config() -> AuthConfig:
    secure = os.getenv("WT_SESSION_SECURE", "true").strip().lower() != "false"
    cookie_name = (
        "__Host-wt_session" if secure
        else os.getenv("WT_SESSION_COOKIE_NAME", "wt_session")
    )
    origins = tuple(
        origin.strip()
        for origin in os.getenv("WT_TRUSTED_ORIGINS", "").split(",")
        if origin.strip()
    )
    return AuthConfig(
        session_secure=secure,
        session_cookie_name=cookie_name,
        trusted_origins=origins,
    )
