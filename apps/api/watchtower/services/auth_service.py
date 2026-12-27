from datetime import datetime, timedelta, timezone

from watchtower.repositories.auth import SqlAuthRepository
from watchtower.security.passwords import verify_password
from watchtower.security.tokens import (
    digest_token,
    new_csrf_token,
    new_session_token,
)


ABSOLUTE_SESSION_LIFETIME = timedelta(hours=24)


class AuthService:
    def __init__(self, repository: SqlAuthRepository):
        self.repository = repository

    def login(self, username: str, password: str) -> dict[str, str] | None:
        account = self.repository.get_user_by_username(username)
        if account is None:
            return None
        if not verify_password(password, account["password_hash"]):
            return None

        now = datetime.now(timezone.utc)
        session_token = new_session_token()
        csrf_token = new_csrf_token()
        self.repository.store_session(
            token_digest=digest_token(session_token),
            csrf_token=csrf_token,
            user_id=account["id"],
            created_at=now,
            expires_at=now + ABSOLUTE_SESSION_LIFETIME,
        )
        return {
            "username": account["username"],
            "session_token": session_token,
            "csrf_token": csrf_token,
        }

    def resolve_session(self, session_token: str, now: datetime) -> dict | None:
        session = self.repository.get_session(digest_token(session_token), now)
        if session is None:
            return None
        account = self.repository.get_user_by_id(session["user_id"])
        if account is None:
            self.repository.revoke_session(digest_token(session_token))
            return None
        if not session.get("csrf_token"):
            self.repository.revoke_session(digest_token(session_token))
            return None
        return {
            "username": account["username"],
            "csrf_token": session["csrf_token"],
        }

    def revoke_session(self, session_token: str) -> None:
        self.repository.revoke_session(digest_token(session_token))
