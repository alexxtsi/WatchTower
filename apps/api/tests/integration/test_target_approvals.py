from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from sqlalchemy import text

from watchtower.database import engine
from watchtower.repositories.sql import SqlMonitorRepository
from watchtower.schemas import MonitorCreate

pytestmark = pytest.mark.skipif(os.getenv("WT_TEST_POSTGRES") != "1", reason="needs disposable PostgreSQL")


def test_approval_lifecycle(client, monkeypatch):
    from watchtower.security import targets
    from ipaddress import ip_address
    monkeypatch.setattr(targets, "resolve", lambda origin: [ip_address("192.168.1.5")])
    path = "/api/v1/approved-targets"
    host = f"{uuid4().hex}.example"
    payload = {"host": host.upper(), "protocol": "https", "port": 443}
    created = client.post(path, json=payload)
    assert created.status_code == 201
    item = f"{path}/{created.json()['id']}"
    repo = SqlMonitorRepository(engine)
    monitor = repo.create(MonitorCreate(name="Association", url=f"https://{host}/status", enabled=False))
    try:
        assert client.post(path, json={**payload, "host": host + "."}).status_code == 409
        assert client.get(item).json()["host"] == host
        assert client.put(item, json={**payload, "description": "Private service"}).status_code == 200
        assert client.patch(item, json={"enabled": False}).status_code == 200
        assert not client.get(item).json()["enabled"]
        assert client.get(item + "/monitors").json() == [{"id": monitor.id, "name": monitor.name}]
    finally:
        assert client.delete(item).status_code == 204
        assert repo.get_by_id(monitor.id).enabled is False
        repo.delete(monitor.id)
    assert client.get(item).status_code == 404


def test_upgrade_preserves_legacy_rows_without_granting_access():
    path = Path(__file__).resolve().parents[2] / "migrations/versions/0a2100000001_target_security.py"
    spec = spec_from_file_location("target_migration", path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    schema = "upgrade_test_" + uuid4().hex
    with engine.connect() as db, db.begin() as transaction:
        db.execute(text(f"CREATE SCHEMA {schema}"))
        db.execute(text(f"SET LOCAL search_path TO {schema}"))
        db.execute(text("CREATE TABLE monitors (id integer PRIMARY KEY)"))
        db.execute(text("INSERT INTO monitors VALUES (1)"))
        with Operations.context(MigrationContext.configure(db)):
            migration.upgrade()
        db.execute(text("INSERT INTO monitors (id) VALUES (2)"))
        assert db.execute(text("SELECT requires_review FROM monitors ORDER BY id")).scalars().all() == [True, False]
        assert db.scalar(text("SELECT count(*) FROM approved_targets")) == 0
        transaction.rollback()
