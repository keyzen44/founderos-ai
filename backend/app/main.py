"""FastAPI application factory."""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import ai, ai_actions, approvals, auth, automations, calendar, dashboard, documents, emails, health, meetings, notifications, presentations, reports, research, search, stakeholders, tasks, trackers, users
from app.config import settings
from app.core.errors import AppError, app_error_handler, http_error_handler, validation_error_handler
from app.core.limits import BodySizeLimitMiddleware
from app.core.schema import check_schema
from app.database import SessionLocal, engine, ensure_sqlite_dir
from app.dependencies import enforce_csrf
from app.services.rbac.seed import seed_rbac

logger = logging.getLogger("founderos")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hooks."""
    ensure_sqlite_dir()
    # Fail fast: a database that is not migrated to head must not serve requests.
    check_schema(engine)
    with SessionLocal() as db:
        seed_rbac(db)
    from app.services.automations import scheduler

    scheduler.start()
    try:
        yield
    finally:
        scheduler.stop()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    # The API reference is for development. Production does not publish it.
    docs_url = None if settings.is_production else "/docs"
    redoc_url = None if settings.is_production else "/redoc"
    openapi_url = None if settings.is_production else "/openapi.json"
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        debug=settings.app_debug,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
        # CSRF applies to every state-changing request; safe methods pass through.
        dependencies=[Depends(enforce_csrf)],
    )

    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*", "X-CSRF-Token"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)

    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(calendar.router, prefix="/api/v1")
    app.include_router(meetings.router, prefix="/api/v1")
    app.include_router(emails.router, prefix="/api/v1")
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(trackers.router, prefix="/api/v1")
    app.include_router(research.router, prefix="/api/v1")
    app.include_router(search.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    app.include_router(presentations.router, prefix="/api/v1")
    app.include_router(ai.router, prefix="/api/v1")
    app.include_router(ai_actions.router, prefix="/api/v1")
    app.include_router(stakeholders.stakeholders_router, prefix="/api/v1")
    app.include_router(stakeholders.requests_router, prefix="/api/v1")
    app.include_router(stakeholders.projects_router, prefix="/api/v1")
    app.include_router(stakeholders.attention_router, prefix="/api/v1")
    app.include_router(tasks.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1")
    app.include_router(notifications.router, prefix="/api/v1")
    app.include_router(approvals.router, prefix="/api/v1")
    app.include_router(automations.router, prefix="/api/v1")

    return app


app = create_app()
