"""Health and readiness endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Liveness probe. Always returns 200 when the process is serving."""
    return {
        "data": {
            "status": "ok",
            "app": settings.app_name,
            "version": "0.1.0",
            "environment": settings.app_env,
        }
    }


@router.get("/health/ready")
def ready(db: Session = Depends(get_db)) -> dict:
    """Readiness probe. Verifies the database connection."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - exercised via fault injection
        return {
            "data": {
                "status": "unavailable",
                "database": "unreachable",
                "detail": type(exc).__name__,
            }
        }
    return {"data": {"status": "ready", "database": "connected"}}
