"""Task and calendar assistance. Both only create proposals; the user confirms each one before anything is saved."""

import datetime as dt
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import PermissionDenied, ValidationError
from app.dependencies import AuthContext
from app.services.ai import proposals as prop
from app.services.ai import service as ai_service
from app.services.ai.provider import Provider

MAX_TASKS = 5
PRIORITIES = ("critical", "high", "medium", "low")
INT_RE = re.compile(r"\d+")

TASK_SYSTEM = (
    "You break a goal into concrete tasks. Use only the goal text. Do not invent deadlines, names or figures. "
    f"Reply with JSON only: {{\"tasks\": [{{\"title\": string, \"priority\": one of {list(PRIORITIES)}}}]}}. "
    f"At most {MAX_TASKS} tasks."
)
EVENT_SYSTEM = (
    "You turn a request into one calendar event. Use only the request text. Never guess a date, time or attendee. "
    "If the request has no date and start time, reply {\"missing\": \"start\"}. "
    "Otherwise reply with JSON only: {\"title\": string, \"starts_at\": \"YYYY-MM-DDTHH:MM\", \"ends_at\": \"YYYY-MM-DDTHH:MM\"}."
)


def _goal(text: str) -> str:
    cleaned = (text or "").strip()
    if len(cleaned) < 3 or len(cleaned) > 1000:
        raise ValidationError("Describe the goal in 3 to 1000 characters.", details=[{"field": "goal", "message": "Use 3 to 1000 characters."}])
    return cleaned


def _validate_tasks(raw: dict[str, Any]) -> list[dict[str, str]]:
    items = raw.get("tasks")
    if not isinstance(items, list):
        raise ValueError("tasks expected")
    out = []
    for item in items[:MAX_TASKS]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()[:200]
        if not title:
            continue
        priority = item.get("priority") if item.get("priority") in PRIORITIES else "medium"
        out.append({"title": title, "priority": priority})
    if not out:
        raise ValueError("no tasks")
    return out


def suggest_tasks(db: Session, ctx: AuthContext, goal: str, provider: Provider | None = None) -> dict[str, Any]:
    if "tasks:manage" not in ctx.permissions:
        raise PermissionDenied("You do not have permission to create tasks.")
    text = _goal(goal)
    result = ai_service.run_action(db, ctx, "assist.tasks", TASK_SYSTEM, f"GOAL:\n{text}", _validate_tasks, provider=provider)
    if result["status"] != "completed":
        return result
    created = []
    for task in result["data"]:
        row = prop.propose(db, ctx, "task.create", task)
        created.append(prop.serialize(row))
    return {"status": "completed", "proposals": created}


def _validate_event(request_text: str):
    request_numbers = {int(n) for n in INT_RE.findall(request_text)}

    def validate(raw: dict[str, Any]) -> dict[str, Any]:
        if raw.get("missing") == "start":
            return {"missing": "start"}
        title = str(raw.get("title", "")).strip()[:200]
        starts, ends = str(raw.get("starts_at", "")), str(raw.get("ends_at", ""))
        if not title:
            raise ValueError("no title")
        try:
            start_dt = dt.datetime.fromisoformat(starts)
            end_dt = dt.datetime.fromisoformat(ends)
        except ValueError as exc:
            raise ValueError("bad time") from exc
        if end_dt <= start_dt:
            raise ValueError("end before start")
        # Every day, year and clock figure must come from the request. Month names are not checked.
        for value in (start_dt.year, start_dt.day, start_dt.hour):
            if value not in request_numbers:
                raise ValueError("date or hour not in request")
        # A zero minute is allowed when the hour was given (for example "10am").
        if start_dt.minute not in request_numbers and start_dt.minute != 0:
            raise ValueError("minute not in request")
        return {"title": title, "starts_at": starts[:16], "ends_at": ends[:16]}

    return validate


def suggest_event(db: Session, ctx: AuthContext, request: str, timezone: str, provider: Provider | None = None) -> dict[str, Any]:
    if "calendar:manage" not in ctx.permissions:
        raise PermissionDenied("You do not have permission to add calendar events.")
    text = _goal(request)
    result = ai_service.run_action(db, ctx, "assist.calendar", EVENT_SYSTEM, f"REQUEST:\n{text}", _validate_event(text), provider=provider)
    if result["status"] != "completed":
        return result
    if result["data"].get("missing"):
        return {"status": "unavailable", "reason": "Give a date and start time for the event.", "code": "missing_start"}
    payload = {**result["data"], "timezone": timezone, "check_conflicts": True}
    row = prop.propose(db, ctx, "calendar.create_event", payload)
    return {"status": "completed", "proposals": [prop.serialize(row)]}
