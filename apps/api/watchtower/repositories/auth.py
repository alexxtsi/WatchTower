from datetime import datetime
from typing import Any

from sqlalchemy import delete, insert, select
from sqlalchemy.engine import Engine

from watchtower.models import auth_sessions, users


class SqlAuthRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def create_user(self, username: str, password_hash: str) -> int:
        stmt = insert(users).values(username=username, password_hash=password_hash).returning(users.c.id)
        with self.engine.begin() as db:
            return db.execute(stmt).scalar_one()

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        stmt = select(users).where(users.c.username == username)
        with self.engine.connect() as db:
            row = db.execute(stmt).mappings().first()
            return dict(row) if row else None

    def store_session(
        self,
        token_digest: bytes,
        user_id: int,
        created_at: datetime,
        expires_at: datetime,
    ) -> None:
        stmt = insert(auth_sessions).values(
            token_digest=token_digest,
            user_id=user_id,
            created_at=created_at,
            expires_at=expires_at,
        )
        with self.engine.begin() as db:
            db.execute(stmt)

    def get_session_user_id(self, token_digest: bytes, now: datetime) -> int | None:
        stmt = select(auth_sessions.c.user_id).where(
            auth_sessions.c.token_digest == token_digest,
            auth_sessions.c.expires_at > now,
        )
        with self.engine.connect() as db:
            return db.scalar(stmt)

    def revoke_session(self, token_digest: bytes) -> None:
        with self.engine.begin() as db:
            db.execute(delete(auth_sessions).where(auth_sessions.c.token_digest == token_digest))
