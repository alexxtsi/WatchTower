import os
from datetime import datetime, timedelta, timezone
from secrets import token_bytes
from uuid import uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from watchtower.database import engine
from watchtower.models import users
from watchtower.repositories.auth import SqlAuthRepository


pytestmark = pytest.mark.skipif(
    os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database"
)


@pytest.fixture
def repository():
    return SqlAuthRepository(engine)


<<<<<<< HEAD
=======
def store_test_session(repository, user_id, created_at=None, expires_at=None):
    created_at = created_at or datetime.now(timezone.utc)
    expires_at = expires_at or created_at + timedelta(hours=24)
    token_digest = token_bytes(32)
    csrf_token = "synthetic-csrf-token"
    repository.store_session(
        token_digest,
        csrf_token,
        user_id,
        created_at,
        expires_at,
    )
    return token_digest


>>>>>>> origin/main
@pytest.fixture
def operator(repository):
    username = f"auth-repo-test-{uuid4().hex}"
    password_hash = "synthetic-password-hash"
    user_id = repository.create_user(username, password_hash)
    yield username, password_hash, user_id
    with engine.begin() as db:
        db.execute(delete(users).where(users.c.id == user_id))


def test_create_user_and_lookup(repository, operator):
    username, password_hash, user_id = operator

    assert repository.get_user_by_username(username) == {
        "id": user_id,
        "username": username,
        "password_hash": password_hash,
    }


def test_lookup_missing_user_returns_none(repository):
    assert repository.get_user_by_username(f"missing-{uuid4().hex}") is None


def test_duplicate_username_does_not_overwrite_original(repository, operator):
    username, password_hash, _ = operator

    with pytest.raises(IntegrityError):
        repository.create_user(username, "different-synthetic-password-hash")

    account = repository.get_user_by_username(username)
    assert account is not None
    assert account["password_hash"] == password_hash


def test_session_lookup_before_expiry(repository, operator):
    _, _, user_id = operator
<<<<<<< HEAD
    token_digest = token_bytes(32)
    created_at = datetime.now(timezone.utc)
    expires_at = created_at + timedelta(hours=1)
    repository.store_session(token_digest, user_id, created_at, expires_at)

    assert repository.get_session_user_id(
        token_digest, expires_at - timedelta(microseconds=1)
    ) == user_id


def test_session_lookup_at_expiry_returns_none(repository, operator):
    _, _, user_id = operator
    token_digest = token_bytes(32)
    created_at = datetime.now(timezone.utc)
    expires_at = created_at + timedelta(hours=1)
    repository.store_session(token_digest, user_id, created_at, expires_at)
=======
    created_at = datetime.now(timezone.utc)
    token_digest = store_test_session(repository, user_id, created_at)

    assert repository.get_session_user_id(
        token_digest, created_at + timedelta(minutes=59)
    ) == user_id


def test_session_lookup_at_inactivity_timeout_returns_none(repository, operator):
    _, _, user_id = operator
    created_at = datetime.now(timezone.utc)
    token_digest = store_test_session(repository, user_id, created_at)

    assert repository.get_session_user_id(
        token_digest, created_at + timedelta(minutes=60)
    ) is None


def test_session_lookup_at_absolute_expiry_returns_none(repository, operator):
    _, _, user_id = operator
    created_at = datetime.now(timezone.utc)
    expires_at = created_at + timedelta(hours=24)
    token_digest = store_test_session(repository, user_id, created_at, expires_at)
>>>>>>> origin/main

    assert repository.get_session_user_id(token_digest, expires_at) is None


def test_unknown_session_digest_returns_none(repository):
    assert repository.get_session_user_id(token_bytes(32), datetime.now(timezone.utc)) is None


def test_revoking_one_session_preserves_another(repository, operator):
    _, _, user_id = operator
    created_at = datetime.now(timezone.utc)
<<<<<<< HEAD
    expires_at = created_at + timedelta(hours=1)
    first_digest, second_digest = token_bytes(32), token_bytes(32)
    repository.store_session(first_digest, user_id, created_at, expires_at)
    repository.store_session(second_digest, user_id, created_at, expires_at)
=======
    expires_at = created_at + timedelta(hours=24)
    first_digest = store_test_session(repository, user_id, created_at, expires_at)
    second_digest = store_test_session(repository, user_id, created_at, expires_at)
>>>>>>> origin/main

    repository.revoke_session(first_digest)
    repository.revoke_session(first_digest)

    now = created_at + timedelta(minutes=1)
    assert repository.get_session_user_id(first_digest, now) is None
    assert repository.get_session_user_id(second_digest, now) == user_id
