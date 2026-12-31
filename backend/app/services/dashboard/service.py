"""Founder dashboard: real records, scoped to what the signed-in user may see."""

import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import as_utc, utcnow
from app.core.work import OPEN_STATUSES, PRIORITY_RANK
from app.dependencies import AuthContext
from app.models import CalendarEventChange, TaskHistory, User
from app.services.calendar.service import list_occurrences
from app.services.calendar.timeutil import local_day_bounds
from app.models import CalendarEvent
from app.services.tasks.service import list_tasks, serialize_task

LIST_LIMIT = 5
ACTIVITY_LIMIT = 12
UPCOMING_DAYS = 7


def _actor_name(db: Session, user_id: int | None) -> str | None:
    user = db.get(User, user_id) if user_id else None
    return user.full_name if user else None


def _conflicting_pairs(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Overlapping pairs among a short list of occurrences (already sorted by start)."""
    pairs = []
    for i, a in enumerate(events):
        for b in events[i + 1 :]:
            if b["occurrence_start"] >= a["occurrence_end"]:
                break
            pairs.append({"first": a["title"], "second": b["title"], "starts_at": b["occurrence_start"]})
    return pairs


def build_dashboard(db: Session, ctx: AuthContext, tz: str) -> dict[str, Any]:
    now = utcnow()
    day_start, day_end = local_day_bounds(now, tz)
    data: dict[str, Any] = {"timezone": tz, "generated_at": now.isoformat()}
    attention: list[dict[str, Any]] = []

    # --- calendar ---
    if "calendar:read" in ctx.permissions:
        today = list_occurrences(db, day_start, day_end)
        upcoming = list_occurrences(db, day_end, day_end + dt.timedelta(days=UPCOMING_DAYS))
        conflicts = _conflicting_pairs(today)
        data["today_meetings"] = today
        data["upcoming"] = upcoming[:LIST_LIMIT]
        data["conflicts_today"] = conflicts
        if conflicts:
            attention.append({"kind": "conflict", "message": f"{len(conflicts)} overlapping event(s) today."})
    else:
        data["today_meetings"], data["upcoming"], data["conflicts_today"] = [], [], []

    # --- tasks ---
    if "tasks:read_all" in ctx.permissions or "tasks:read_assigned" in ctx.permissions:
        visible = list_tasks(db, ctx, tz, view="all", now=now)
    else:
        visible = []
    open_tasks = [t for t in visible if t.status in OPEN_STATUSES]
    overdue = [t for t in open_tasks if t.due_at is not None and as_utc(t.due_at) < now]
    due_today = [t for t in open_tasks if t.due_at is not None and day_start <= as_utc(t.due_at) < day_end]
    blocked = [t for t in visible if t.status == "blocked"]
    priority = sorted(open_tasks, key=lambda t: (PRIORITY_RANK[t.priority], t.due_at is None, as_utc(t.due_at) if t.due_at else now, t.id))

    data["priority_tasks"] = [serialize_task(t, tz, now=now) for t in priority[:LIST_LIMIT]]
    data["overdue_tasks"] = [serialize_task(t, tz, now=now) for t in sorted(overdue, key=lambda t: as_utc(t.due_at))[:LIST_LIMIT]]
    data["counts"] = {
        "open_tasks": len(open_tasks),
        "overdue_tasks": len(overdue),
        "due_today": len(due_today),
        "blocked_tasks": len(blocked),
        "meetings_today": len(data["today_meetings"]),
    }
    if overdue:
        attention.append({"kind": "overdue", "message": f"{len(overdue)} task(s) are past their deadline."})
    if blocked:
        attention.append({"kind": "blocked", "message": f"{len(blocked)} task(s) are blocked."})

    # Approvals arrive with the approval centre (Stage 9). Say so rather than inventing a count.
    data["pending_approvals"] = {"count": None, "reason": "The approval centre is delivered in Stage 9."}
    data["attention"] = attention

    # --- activity: recent changes to records this user can see ---
    visible_ids = [t.id for t in visible]
    activity: list[dict[str, Any]] = []
    if visible_ids:
        for row in db.scalars(
            select(TaskHistory).where(TaskHistory.task_id.in_(visible_ids)).order_by(TaskHistory.created_at.desc()).limit(ACTIVITY_LIMIT)
        ):
            task = next((t for t in visible if t.id == row.task_id), None)
            activity.append(
                {
                    "kind": "task",
                    "entity_id": row.task_id,
                    "title": task.title if task else "Task",
                    "action": row.action,
                    "actor": _actor_name(db, row.actor_user_id),
                    "created_at": as_utc(row.created_at).isoformat(),
                }
            )
    if "calendar:read" in ctx.permissions:
        for row in db.scalars(select(CalendarEventChange).order_by(CalendarEventChange.created_at.desc()).limit(ACTIVITY_LIMIT)):
            activity.append(
                {
                    "kind": "calendar",
                    "entity_id": row.event_id,
                    "title": _event_title(db, row.event_id),
                    "action": row.action,
                    "actor": _actor_name(db, row.actor_user_id),
                    "created_at": as_utc(row.created_at).isoformat(),
                }
            )
    activity.sort(key=lambda a: a["created_at"], reverse=True)
    data["activity"] = activity[:ACTIVITY_LIMIT]
    return data


def _event_title(db: Session, event_id: int) -> str:
    event = db.get(CalendarEvent, event_id)
    return event.title if event else "Event"


def briefing_status() -> dict[str, Any]:
    """The AI briefing needs the assistant (Stage 8). Report that explicitly."""
    return {"status": "unavailable", "reason": "briefing_unavailable", "message": "The AI briefing is delivered in Stage 8."}
