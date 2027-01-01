"""Startup check that the database schema matches the migrations in this release.

The app refuses to start against a database that has no migration record or is
behind the repository head. Serving requests against a half-built schema causes
errors later, which are harder to diagnose than a clear startup failure.
"""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPGRADE_HINT = "Run `alembic upgrade head` in the backend folder, then start the app again."


class SchemaOutOfDate(RuntimeError):
    """The database is not at the migration head this release needs."""


def head_revision() -> str:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return ScriptDirectory.from_config(config).get_current_head()


def current_revision(engine: Engine) -> str | None:
    if "alembic_version" not in inspect(engine).get_table_names():
        return None
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def check_schema(engine: Engine) -> None:
    """Raise SchemaOutOfDate unless the database is at the head revision."""
    head = head_revision()
    current = current_revision(engine)
    if current is None:
        raise SchemaOutOfDate(f"The database has no migration record. {UPGRADE_HINT}")
    if current != head:
        raise SchemaOutOfDate(f"The database is at migration {current} but this release needs {head}. {UPGRADE_HINT}")
