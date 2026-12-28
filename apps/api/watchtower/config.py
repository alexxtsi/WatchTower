import os
from dataclasses import dataclass


OPERATOR_USERNAME = "operator"


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str | None
    chat_id: str | None

    @property
    def configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str | None
    chat_id: str | None

    @property
    def configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)


@dataclass(frozen=True)
class AuthConfig:
    session_secure: bool
    session_cookie_name: str
    trusted_origins: tuple[str, ...]


def get_telegram_config() -> TelegramConfig:
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or None
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip() or None
    return TelegramConfig(bot_token=bot_token, chat_id=chat_id)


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
