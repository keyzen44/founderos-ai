"""Global search across the records a user is allowed to see.

Each source is searched through the same list function its module uses, so the
module's own row-level rules apply. A source the user cannot read is skipped
without saying what it contained.
"""

import re
from typing import Any, Callable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import PermissionDenied, ValidationError
from app.core.time import utcnow
from app.dependencies import AuthContext
from app.models import Stakeholder, StakeholderNote
from app.services.documents.service import list_documents
from app.services.meetings.service import list_meetings
from app.services.research.service import list_reports
from app.services.stakeholders.service import list_requests, list_stakeholders
from app.services.tasks.service import list_tasks
from app.services.users.service import get_settings

CATEGORIES: dict[str, dict[str, str]] = {
    "tasks": {"label": "Tasks", "path": "/app/tasks"},
    "meetings": {"label": "Meetings", "path": "/app/meetings"},
    "stakeholders": {"label": "Stakeholders", "path": "/app/stakeholders"},
    "requests": {"label": "Stakeholder requests", "path": "/app/stakeholders"},
    "notes": {"label": "Stakeholder notes", "path": "/app/stakeholders"},
    "documents": {"label": "Documents", "path": "/app/documents"},
    "research": {"label": "Research", "path": "/app/research"},
}
PER_CATEGORY = 8
MAX_QUERY = 120


def _excerpt(text: Optional[str], q: str, width: int = 90) -> str:
    if not text:
        return ""
    flat = re.sub(r"\s+", " ", text).strip()
    idx = flat.lower().find(q.lower())
    if idx < 0:
        return flat[:width] + ("…" if len(flat) > width else "")
    start = max(0, idx - 30)
    snippet = flat[start : start + width]
    return ("…" if start > 0 else "") + snippet + ("…" if start + width < len(flat) else "")


def _hit(kind: str, record_id: int, title: str, snippet: str, extra: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    return {
        "category": kind,
        "category_label": CATEGORIES[kind]["label"],
        "id": record_id,
        "title": title,
        "snippet": snippet,
        "path": CATEGORIES[kind]["path"],
        **(extra or {}),
    }


def _contains(q: str, *fields: Optional[str]) -> bool:
    needle = q.lower()
    return any(f and needle in f.lower() for f in fields)


def _search_tasks(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    tz = get_settings(db, ctx.user).timezone
    rows = list_tasks(db, ctx, tz, view="all", q=q, now=utcnow())
    return [_hit("tasks", t.id, t.title, _excerpt(t.description or t.title, q)) for t in rows[:PER_CATEGORY]]


def _search_meetings(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    rows = list_meetings(db, ctx, q=q)
    return [_hit("meetings", m.id, m.title, _excerpt(m.agenda or m.location or m.title, q)) for m in rows[:PER_CATEGORY]]


def _search_stakeholders(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    rows = list_stakeholders(db, ctx, q=q, category=None, project_id=None)
    return [_hit("stakeholders", s.id, s.name, _excerpt(f"{s.organization} {s.role_title}".strip(), q)) for s in rows[:PER_CATEGORY]]


def _search_requests(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    rows = list_requests(db, ctx, status=None, stakeholder_id=None, mine=False)
    matched = [r for r in rows if _contains(q, r.title, r.description)]
    return [_hit("requests", r.id, r.title, _excerpt(r.description or r.title, q), {"stakeholder_id": r.stakeholder_id}) for r in matched[:PER_CATEGORY]]


def _search_notes(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    visible = [s.id for s in list_stakeholders(db, ctx, q=None, category=None, project_id=None)]
    if not visible:
        return []
    stmt = (
        select(StakeholderNote, Stakeholder.name)
        .join(Stakeholder, Stakeholder.id == StakeholderNote.stakeholder_id)
        .where(StakeholderNote.stakeholder_id.in_(visible), StakeholderNote.body.ilike(f"%{q.replace('%', '').replace('_', '')}%"))
        .order_by(StakeholderNote.created_at.desc())
        .limit(PER_CATEGORY)
    )
    return [
        _hit("notes", note.id, f"Note on {name}", _excerpt(note.body, q), {"stakeholder_id": note.stakeholder_id})
        for note, name in db.execute(stmt).all()
    ]


def _search_documents(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    rows = list_documents(db, ctx, doc_type=None, q=q)
    return [_hit("documents", d.id, d.title, _excerpt(d.title, q)) for d in rows[:PER_CATEGORY]]


def _search_research(db: Session, ctx: AuthContext, q: str) -> list[dict[str, Any]]:
    rows = list_reports(db, ctx, category=None, q=q)
    return [_hit("research", r.id, r.title, _excerpt(r.body or r.query or r.title, q)) for r in rows[:PER_CATEGORY]]


SEARCHERS: dict[str, Callable[[Session, AuthContext, str], list[dict[str, Any]]]] = {
    "tasks": _search_tasks,
    "meetings": _search_meetings,
    "stakeholders": _search_stakeholders,
    "requests": _search_requests,
    "notes": _search_notes,
    "documents": _search_documents,
    "research": _search_research,
}


def clean_query(raw: str) -> str:
    q = (raw or "").strip()
    if len(q) < 2:
        raise ValidationError("Type at least two characters.", details=[{"field": "q", "message": "Use at least two characters."}])
    if len(q) > MAX_QUERY:
        raise ValidationError("Keep the search under 120 characters.", details=[{"field": "q", "message": "Too long."}])
    return q


def search(db: Session, ctx: AuthContext, raw_q: str, categories: Optional[list[str]] = None, limit_per_category: int = PER_CATEGORY) -> dict[str, Any]:
    q = clean_query(raw_q)
    chosen = [c for c in (categories or list(SEARCHERS)) if c in SEARCHERS]
    groups: list[dict[str, Any]] = []
    skipped: list[str] = []
    for key in chosen:
        try:
            hits = SEARCHERS[key](db, ctx, q)[:limit_per_category]
        except PermissionDenied:
            skipped.append(CATEGORIES[key]["label"])
            continue
        if hits:
            groups.append({"category": key, "label": CATEGORIES[key]["label"], "results": hits})
    return {
        "query": q,
        "total": sum(len(g["results"]) for g in groups),
        "groups": groups,
        "skipped": skipped,
    }


def suggest(db: Session, ctx: AuthContext, raw_q: str) -> list[dict[str, Any]]:
    """Up to six quick suggestions, using the same permission rules as search."""
    result = search(db, ctx, raw_q, limit_per_category=2)
    out = []
    for g in result["groups"]:
        for hit in g["results"]:
            out.append({"category": hit["category"], "category_label": hit["category_label"], "title": hit["title"], "path": hit["path"], "id": hit["id"]})
    return out[:6]
