"""The app refuses to start against a database that is not migrated to the release head."""

import pytest
from sqlalchemy import create_engine, text

from app.core.schema import SchemaOutOfDate, check_schema, current_revision, head_revision


def _engine(tmp_path, name="schema.db"):
    return create_engine(f"sqlite:///{tmp_path / name}")


def test_empty_database_is_refused(tmp_path):
    with pytest.raises(SchemaOutOfDate, match="no migration record"):
        check_schema(_engine(tmp_path))


def test_database_behind_head_is_refused(tmp_path):
    engine = _engine(tmp_path)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)"))
        conn.execute(text("INSERT INTO alembic_version VALUES ('0000old')"))
    with pytest.raises(SchemaOutOfDate, match="alembic upgrade head"):
        check_schema(engine)


def test_database_at_head_is_accepted(tmp_path):
    engine = _engine(tmp_path)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)"))
        conn.execute(text("INSERT INTO alembic_version VALUES (:h)"), {"h": head_revision()})
    check_schema(engine)
    assert current_revision(engine) == head_revision()
