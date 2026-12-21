import os

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from watchtower.database import engine
from watchtower.models import monitors


@pytest.mark.skipif(os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database")
def test_invalid_interval_rejected_by_database():
    with pytest.raises(IntegrityError), engine.begin() as db:
        db.execute(insert(monitors).values(
            name="Bad", url="tcp://127.0.0.1:8081", interval_seconds=9, enabled=True
        ))
