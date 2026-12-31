"""Authorised context for AI actions. Only fixed sources, each read through the module's own
permission-checked list function. There is no free-form query and no raw SQL.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import PermissionDenied
from app.dependencies import AuthContext

MAX_ITEMS = 20
MAX_TEXT = 400


def _text(value: Any) -> str:
    return str(value or "")[:MAX_TEXT]


def _tasks(db: Session, ctx: AuthContext) -> list[dict[str, Any]]:
    from app.services.tasks.service import list_tasks

    rows = list_tasks(db, ctx, "UTC", view="all")
    return [{"id": t.id, "title": _text(t.title), "status": t.status, "priority": t.priority, "description": _text(t.description)} for t in rows[:MAX_ITEMS]]


def _meetings(db: Session, ctx: AuthContext) -> list[dict[str, Any]]:
    from app.services.meetings.service import list_meetings

    rows = list_meetings(db, ctx)
    return [{"id": m.id, "title": _text(m.title), "location": _text(m.location), "agenda": _text(m.agenda)} for m in rows[:MAX_ITEMS]]


def _stakeholder_requests(db: Session, ctx: AuthContext) -> list[dict[str, Any]]:
    from app.services.stakeholders.service import list_requests

    rows = list_requests(db, ctx, status=None, stakeholder_id=None, mine=False)
    return [{"id": r.id, "title": _text(r.title), "status": r.status, "description": _text(r.description)} for r in rows[:MAX_ITEMS]]


SOURCES = {
    "tasks": _tasks,
    "meetings": _meetings,
    "stakeholder_requests": _stakeholder_requests,
}


def gather(db: Session, ctx: AuthContext, names: list[str] | None = None) -> dict[str, Any]:
    """Return records the user may read. Sources they may not read are listed as skipped, not guessed."""
    chosen = [n for n in (names or list(SOURCES)) if n in SOURCES]
    data: dict[str, list[dict[str, Any]]] = {}
    skipped: list[str] = []
    for name in chosen:
        try:
            data[name] = SOURCES[name](db, ctx)
        except PermissionDenied:
            skipped.append(name)
    return {"sources": data, "skipped": skipped, "limit_per_source": MAX_ITEMS}
