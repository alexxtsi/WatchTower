import os
from datetime import datetime, timedelta, timezone
from secrets import token_bytes
from uuid import uuid4

import pytest
from psycopg.errors import UniqueViolation
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError

from watchtower.database import engine
from watchtower.models import auth_sessions, users


pytestmark = pytest.mark.skipif(
    os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database"
)


@pytest.fixture
def db():
    # Closing the connection rolls back each test's uncommitted data.
    with engine.connect() as connection:
        yield connection


@pytest.fixture
def user_values():
    return {"username": f"auth-test-{uuid4().hex}", "password_hash": "synthetic-hash"}


@pytest.fixture
def session_values(db, user_values):
    user_id = db.execute(insert(users).values(user_values).returning(users.c.id)).scalar_one()
    created_at = datetime.now(timezone.utc)
    return {
        "token_digest": token_bytes(32),
        "user_id": user_id,
        "created_at": created_at,
<<<<<<< HEAD
        "expires_at": created_at + timedelta(hours=1),
=======
        "last_activity_at": created_at,
        "expires_at": created_at + timedelta(hours=24),
        "csrf_token": "synthetic-csrf-token",
>>>>>>> origin/main
    }


def test_stores_valid_session(db, session_values):
    db.execute(insert(auth_sessions).values(session_values))

    session = db.execute(
        select(auth_sessions).where(auth_sessions.c.token_digest == session_values["token_digest"])
    ).mappings().one()
    assert dict(session) == session_values


def test_rejects_duplicate_username(db, user_values):
    db.execute(insert(users).values(user_values))

    with pytest.raises(IntegrityError) as error:
        db.execute(insert(users).values(user_values))
    assert isinstance(error.value.orig, UniqueViolation)


def test_rejects_blank_username(db, user_values):
    with pytest.raises(IntegrityError) as error:
        db.execute(insert(users).values(user_values | {"username": " \t\n"}))
    assert error.value.orig.diag.constraint_name == "user_username_not_blank"


def test_rejects_duplicate_token_digest(db, session_values):
    db.execute(insert(auth_sessions).values(session_values))

    with pytest.raises(IntegrityError) as error:
        db.execute(insert(auth_sessions).values(session_values))
    assert isinstance(error.value.orig, UniqueViolation)


@pytest.mark.parametrize("expiry_offset_seconds", [0, -1])
def test_rejects_invalid_expiry(db, session_values, expiry_offset_seconds):
    expires_at = session_values["created_at"] + timedelta(seconds=expiry_offset_seconds)

    with pytest.raises(IntegrityError) as error:
        db.execute(insert(auth_sessions).values(session_values | {"expires_at": expires_at}))
    assert error.value.orig.diag.constraint_name == "auth_session_expiry"


def test_rejects_short_token_digest(db, session_values):
    with pytest.raises(IntegrityError) as error:
        db.execute(insert(auth_sessions).values(session_values | {"token_digest": token_bytes(31)}))
    assert error.value.orig.diag.constraint_name == "auth_session_digest_length"


def test_deleting_user_deletes_session(db, session_values):
    db.execute(insert(auth_sessions).values(session_values))
    db.execute(delete(users).where(users.c.id == session_values["user_id"]))

    assert db.scalar(
        select(auth_sessions.c.token_digest)
        .where(auth_sessions.c.token_digest == session_values["token_digest"])
    ) is None
