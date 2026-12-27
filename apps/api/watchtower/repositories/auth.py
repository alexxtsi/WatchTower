<<<<<<< HEAD
from datetime import datetime
from typing import Any

from sqlalchemy import delete, insert, select
=======
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, insert, select, update
>>>>>>> origin/main
from sqlalchemy.engine import Engine

from watchtower.models import auth_sessions, users


<<<<<<< HEAD
=======
INACTIVITY_TIMEOUT = timedelta(minutes=60)


>>>>>>> origin/main
class SqlAuthRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def create_user(self, username: str, password_hash: str) -> int:
<<<<<<< HEAD
        stmt = insert(users).values(username=username, password_hash=password_hash).returning(users.c.id)
=======
        stmt = insert(users).values(
            username=username, password_hash=password_hash
        ).returning(users.c.id)
>>>>>>> origin/main
        with self.engine.begin() as db:
            return db.execute(stmt).scalar_one()

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        stmt = select(users).where(users.c.username == username)
        with self.engine.connect() as db:
            row = db.execute(stmt).mappings().first()
            return dict(row) if row else None

<<<<<<< HEAD
    def store_session(
        self,
        token_digest: bytes,
=======
    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        stmt = select(users).where(users.c.id == user_id)
        with self.engine.connect() as db:
            row = db.execute(stmt).mappings().first()
            return dict(row) if row else None

    def store_session(
        self,
        token_digest: bytes,
        csrf_token: str,
>>>>>>> origin/main
        user_id: int,
        created_at: datetime,
        expires_at: datetime,
    ) -> None:
        stmt = insert(auth_sessions).values(
            token_digest=token_digest,
<<<<<<< HEAD
            user_id=user_id,
            created_at=created_at,
=======
            csrf_token=csrf_token,
            user_id=user_id,
            created_at=created_at,
            last_activity_at=created_at,
>>>>>>> origin/main
            expires_at=expires_at,
        )
        with self.engine.begin() as db:
            db.execute(stmt)

<<<<<<< HEAD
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
=======
    def get_session(self, token_digest: bytes, now: datetime) -> dict[str, Any] | None:
        match = (
            (auth_sessions.c.token_digest == token_digest)
            & (auth_sessions.c.expires_at > now)
            & (auth_sessions.c.last_activity_at + INACTIVITY_TIMEOUT > now)
        )
        with self.engine.begin() as db:
            row = db.execute(
                select(auth_sessions).where(match)
            ).mappings().first()
            if row is None:
                return None
            db.execute(
                update(auth_sessions)
                .where(auth_sessions.c.token_digest == token_digest)
                .values(last_activity_at=now)
            )
            return dict(row)

    def get_session_user_id(self, token_digest: bytes, now: datetime) -> int | None:
        session = self.get_session(token_digest, now)
        return session["user_id"] if session else None

    def revoke_session(self, token_digest: bytes) -> None:
        with self.engine.begin() as db:
            db.execute(
                delete(auth_sessions).where(
                    auth_sessions.c.token_digest == token_digest
                )
            )
>>>>>>> origin/main
