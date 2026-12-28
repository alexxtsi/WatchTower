from datetime import datetime, timedelta, timezone

from watchtower.config import OPERATOR_USERNAME
from watchtower.repositories.auth import SqlAuthRepository
from watchtower.security.passwords import verify_password
from watchtower.security.tokens import (
    digest_token,
    new_csrf_token,
    new_session_token,
)


ABSOLUTE_SESSION_LIFETIME = timedelta(hours=24)
LOGIN_WINDOW = timedelta(minutes=1)
LOGIN_ATTEMPT_LIMIT = 10


class LoginRateLimitedError(Exception):
    pass


class AuthService:
    def __init__(self, repository: SqlAuthRepository):
        self.repository = repository

    def login(self, username: str, password: str) -> dict[str, str] | None:
        if not self.repository.take_login_attempt(LOGIN_ATTEMPT_LIMIT, LOGIN_WINDOW):
            raise LoginRateLimitedError()
        if username != OPERATOR_USERNAME:
            return None
        account = self.repository.get_user_by_username(username)
        if account is None:
            return None
        if not verify_password(password, account["password_hash"]):
            return None

        now = datetime.now(timezone.utc)
        session_token = new_session_token()
        csrf_token = new_csrf_token()
        stored = self.repository.store_session(
            token_digest=digest_token(session_token),
            csrf_token=csrf_token,
            user_id=account["id"],
            created_at=now,
            expires_at=now + ABSOLUTE_SESSION_LIFETIME,
            password_hash=account["password_hash"],
        )
        if not stored:
            return None
        return {
            "username": account["username"],
            "session_token": session_token,
            "csrf_token": csrf_token,
        }

    def resolve_session(self, session_token: str, now: datetime) -> dict | None:
        digest = digest_token(session_token)
        session = self.repository.get_session(digest, now)
        if session is None:
            return None
        account = self.repository.get_user_by_id(session["user_id"])
        if account is None or account["username"] != OPERATOR_USERNAME or not session["csrf_token"]:
            self.repository.revoke_session(digest)
            return None
        return {
            "username": account["username"],
            "csrf_token": session["csrf_token"],
        }

    def revoke_session(self, session_token: str) -> None:
        self.repository.revoke_session(digest_token(session_token))
