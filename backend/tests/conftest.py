"""Shared pytest fixtures.

Each test runs against a fresh SQLite database with the schema created from the
models and the RBAC catalogue seeded. Environment overrides are set before the
application is imported so settings pick them up.
"""

import os
import tempfile

_tmp_db = tempfile.NamedTemporaryFile(prefix="founderos_test_", suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing for tests only
os.environ["AUTH_EXPOSE_RESET_TOKEN"] = "true"  # tests read reset tokens from the response
os.environ["APP_ENV"] = "development"
os.environ["AUTOMATIONS_SCHEDULER_ENABLED"] = "false"  # tests run workflows explicitly

import atexit  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def _remove_test_database() -> None:
    """Delete the temporary database when the test run ends (dispose first so the file is not held open)."""
    from app.database import engine as _engine

    _engine.dispose()
    try:
        os.remove(_tmp_db.name)
    except OSError:
        pass


atexit.register(_remove_test_database)

from app.core.rate_limit import rate_limiter  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.services.rbac.seed import seed_rbac  # noqa: E402


def _stamp_head(engine) -> None:
    """Record the migration head, as `alembic upgrade head` would, so the startup check passes."""
    from app.core.schema import head_revision

    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
        conn.exec_driver_sql("DELETE FROM alembic_version")
        conn.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES (?)", (head_revision(),))


@pytest.fixture(autouse=True)
def fresh_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    _stamp_head(engine)
    with SessionLocal() as db:
        seed_rbac(db)
    rate_limiter.reset()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
