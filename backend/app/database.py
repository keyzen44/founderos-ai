"""Database engine, session factory and FastAPI dependency."""

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

_connect_args: dict = {}
if settings.database_url.startswith("sqlite"):
    # Required for SQLite under threaded servers (uvicorn workers).
    _connect_args["check_same_thread"] = False

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_sqlite_dir() -> None:
    """Create the directory for a file-based SQLite database if needed."""
    if settings.database_url.startswith("sqlite"):
        # e.g. sqlite:///./data/founderos.db
        raw = settings.database_url.split("///", 1)[-1]
        path = Path(raw)
        if path.suffix:
            path.parent.mkdir(parents=True, exist_ok=True)
