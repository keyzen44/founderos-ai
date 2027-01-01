"""Shared pytest fixtures.

Each test runs against a fresh SQLite database with the schema created from the
models and the RBAC catalogue seeded. Environment overrides are set before the
application is imported so settings pick them up.
"""

import os
import tempfile

_tmp_db = tempfile.NamedTemporaryFile(prefix="founderos_test_", suffix=".db", delete=False)
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing for tests only
os.environ["AUTH_EXPOSE_RESET_TOKEN"] = "true"  # tests read reset tokens from the response
os.environ["APP_ENV"] = "development"
os.environ["AUTOMATIONS_SCHEDULER_ENABLED"] = "false"  # tests run workflows explicitly

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import rate_limiter  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.services.rbac.seed import seed_rbac  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_rbac(db)
    rate_limiter.reset()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
