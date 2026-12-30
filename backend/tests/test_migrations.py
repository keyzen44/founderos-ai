import os
import subprocess
import sys
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.models import Base

BACKEND = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {
    "users", "roles", "permissions", "role_permissions", "user_settings",
    "user_sessions", "password_reset_tokens", "audit_logs",
}


def _alembic(args, url):
    env = {**os.environ, "DATABASE_URL": url}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND, env=env, capture_output=True, text=True, check=True,
    )


def test_migrations_build_the_schema_and_match_the_models(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrate.db'}"
    _alembic(["upgrade", "head"], url)
    engine = create_engine(url)
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], f"models and migrations have drifted: {diff}"


def test_migrations_downgrade_cleanly(tmp_path):
    url = f"sqlite:///{tmp_path / 'downgrade.db'}"
    _alembic(["upgrade", "head"], url)
    _alembic(["downgrade", "base"], url)
    remaining = set(inspect(create_engine(url)).get_table_names())
    assert not (EXPECTED_TABLES & remaining)
