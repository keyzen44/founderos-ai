"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import health
from app.config import settings
from app.core.errors import AppError, app_error_handler, http_error_handler
from app.database import ensure_sqlite_dir
from fastapi import HTTPException


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hooks."""
    ensure_sqlite_dir()
    # Stage 2+: run migrations check, start scheduler, warm AI provider status.
    yield
    # Stage 9+: shut down the scheduler.


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.app_debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_error_handler)

    app.include_router(health.router, prefix="/api/v1")

    return app


app = create_app()
