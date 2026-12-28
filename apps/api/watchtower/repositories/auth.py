from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import case, delete, func, insert, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine

from watchtower.models import auth_login_window, auth_sessions, users


INACTIVITY_TIMEOUT = timedelta(minutes=60)


class SqlAuthRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def create_user(self, username: str, password_hash: str) -> int:
        stmt = insert(users).values(
            username=username, password_hash=password_hash
        ).returning(users.c.id)
        with self.engine.begin() as db:
            return db.execute(stmt).scalar_one()

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        stmt = select(users).where(users.c.username == username)
        with self.engine.connect() as db:
            row = db.execute(stmt).mappings().first()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        stmt = select(users).where(users.c.id == user_id)
        with self.engine.connect() as db:
            row = db.execute(stmt).mappings().first()
            return dict(row) if row else None

    def take_login_attempt(self, limit: int, window: timedelta) -> bool:
        now = func.now()
        started_at = auth_login_window.c.started_at
        attempts = auth_login_window.c.attempts
        expired = started_at + window <= now
        stmt = pg_insert(auth_login_window).values(id=1, started_at=now, attempts=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=[auth_login_window.c.id],
            set_={
                "started_at": case((expired, now), else_=started_at),
                "attempts": case((expired, 1), else_=attempts + 1),
            },
            where=or_(expired, attempts < limit),
        ).returning(auth_login_window.c.id)
        with self.engine.begin() as db:
            return db.scalar(stmt) is not None

    def store_session(
        self,
        token_digest: bytes,
        csrf_token: str,
        user_id: int,
        created_at: datetime,
        expires_at: datetime,
        *,
        password_hash: str,
    ) -> bool:
        stmt = insert(auth_sessions).values(
            token_digest=token_digest,
            csrf_token=csrf_token,
            user_id=user_id,
            created_at=created_at,
            last_activity_at=created_at,
            expires_at=expires_at,
        )
        with self.engine.begin() as db:
            # Serialize session issuance with CLI password reset.
            account = db.scalar(select(users.c.id).where(
                users.c.id == user_id,
                users.c.password_hash == password_hash,
            ).with_for_update())
            if account is None:
                return False
            db.execute(stmt)
            return True

    def reset_password(self, username: str, password_hash: str) -> bool:
        with self.engine.begin() as db:
            user_id = db.scalar(update(users).where(
                users.c.username == username,
            ).values(password_hash=password_hash).returning(users.c.id))
            if user_id is None:
                return False
            db.execute(delete(auth_sessions).where(auth_sessions.c.user_id == user_id))
            return True

    def get_session(self, token_digest: bytes, now: datetime) -> dict[str, Any] | None:
        with self.engine.begin() as db:
            row = db.execute(
                select(auth_sessions)
                .where(auth_sessions.c.token_digest == token_digest)
                .with_for_update()
            ).mappings().first()
            if row is None:
                return None
            if (
                row["expires_at"] <= now
                or row["last_activity_at"] + INACTIVITY_TIMEOUT <= now
            ):
                db.execute(delete(auth_sessions).where(
                    auth_sessions.c.token_digest == token_digest
                ))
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
