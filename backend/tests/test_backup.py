"""The backup script copies a consistent, valid SQLite file."""

import importlib.util
import sqlite3
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backup_db.py"


def _load():
    spec = importlib.util.spec_from_file_location("backup_db", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_backup_copies_database_and_passes_integrity_check(tmp_path):
    mod = _load()
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as conn:
        conn.execute("create table notes (id integer primary key, body text)")
        conn.execute("insert into notes (body) values ('kept')")
    target = mod.backup(source, tmp_path / "out")
    assert target.exists() and target.parent == tmp_path / "out"
    with sqlite3.connect(target) as conn:
        assert conn.execute("select body from notes").fetchone() == ("kept",)


def test_missing_database_is_reported_not_created(tmp_path):
    mod = _load()
    with pytest.raises(FileNotFoundError):
        mod.backup(tmp_path / "missing.db", tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_only_sqlite_urls_are_accepted(tmp_path):
    mod = _load()
    with pytest.raises(ValueError):
        mod.sqlite_path_from_url("postgresql+psycopg://u:p@db/founderos")


def test_relative_sqlite_url_resolves_from_backend_folder():
    mod = _load()
    path = mod.sqlite_path_from_url("sqlite:///./data/founderos.db")
    assert path == (mod.BACKEND / "data" / "founderos.db").resolve()
