"""Calendar events: validation, recurrence, conflict detection and change history."""

import datetime as dt
import json
from typing import Any

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.time import as_utc, utcnow
from app.models import CalendarEvent, CalendarEventChange, User
from app.schemas.calendar import EventIn
from app.services.calendar.timeutil import local_naive, occurrences, parse_local, to_local_wall

MAX_EVENT_DURATION = dt.timedelta(days=30)
MAX_RANGE = dt.timedelta(days=100)
JSON_FIELDS = {"attendees_json", "reminders_json"}
TRACKED_FIELDS = (
    "title", "description", "timezone", "starts_at", "ends_at", "location", "meeting_link",
    "attendees_json", "reminders_json", "recurrence", "recurrence_until",
)
RESCHEDULE_FIELDS = {"starts_at", "ends_at", "timezone", "recurrence", "recurrence_until"}


# --- normalisation ---------------------------------------------------------

def _field_error(message: str, field: str) -> ValidationError:
    return ValidationError(message, details=[{"field": field, "message": message}])


def normalise(data: EventIn) -> dict[str, Any]:
    """Validate an EventIn and return the column values to store (UTC times)."""
    start = parse_local(data.starts_at, data.timezone, "starts_at")
    end = parse_local(data.ends_at, data.timezone, "ends_at")
    if end <= start:
        raise _field_error("The end must be after the start.", "ends_at")
    if end - start > MAX_EVENT_DURATION:
        raise _field_error("Events can last at most 30 days.", "ends_at")

    recurrence = data.recurrence
    until = data.recurrence_until if recurrence != "none" else None
    if until is not None and until < local_naive(start, data.timezone).date():
        raise _field_error("The repeat-until date must be on or after the first occurrence.", "recurrence_until")

    return {
        "title": data.title,
        "description": data.description,
        "timezone": data.timezone,
        "starts_at": start,
        "ends_at": end,
        "location": data.location,
        "meeting_link": data.meeting_link,
        "attendees_json": json.dumps(sorted(set(data.attendees))),
        "reminders_json": json.dumps(sorted(set(data.reminders_minutes))),
        "recurrence": recurrence,
        "recurrence_until": until,
    }


def _validated(merged: dict[str, Any]) -> EventIn:
    try:
        return EventIn(**merged)
    except PydanticValidationError as exc:
        details = [
            {"field": str(err["loc"][-1]) if err.get("loc") else "request", "message": err["msg"]}
            for err in exc.errors()
        ]
        raise ValidationError("Check the highlighted fields.", details=details)


# --- serialisation ---------------------------------------------------------

def serialize_event(event: CalendarEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "title": event.title,
        "description": event.description,
        "timezone": event.timezone,
        "starts_at": as_utc(event.starts_at).isoformat(),
        "ends_at": as_utc(event.ends_at).isoformat(),
        "starts_local": to_local_wall(event.starts_at, event.timezone),
        "ends_local": to_local_wall(event.ends_at, event.timezone),
        "location": event.location,
        "meeting_link": event.meeting_link,
        "attendees": json.loads(event.attendees_json or "[]"),
        "reminders_minutes": json.loads(event.reminders_json or "[]"),
        "recurrence": event.recurrence,
        "recurrence_until": event.recurrence_until.isoformat() if event.recurrence_until else None,
        "is_recurring": event.recurrence != "none",
        "created_by": event.created_by,
    }


def _serialize_occurrence(event: CalendarEvent, start: dt.datetime, end: dt.datetime) -> dict[str, Any]:
    item = serialize_event(event)
    item.update(
        event_id=event.id,
        occurrence_start=start.isoformat(),
        occurrence_end=end.isoformat(),
        occurrence_starts_local=to_local_wall(start, event.timezone),
        occurrence_ends_local=to_local_wall(end, event.timezone),
    )
    return item


def _plain(attr: str, value: Any) -> Any:
    if isinstance(value, dt.datetime):
        return as_utc(value).isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if attr in JSON_FIELDS:
        return json.loads(value or "[]")
    return value


def _same(attr: str, old: Any, new: Any) -> bool:
    if isinstance(old, dt.datetime) or isinstance(new, dt.datetime):
        return as_utc(old) == as_utc(new)
    return old == new


# --- queries ---------------------------------------------------------------

def _live_events(db: Session) -> list[CalendarEvent]:
    return list(db.scalars(select(CalendarEvent).where(CalendarEvent.deleted_at.is_(None))))


def get_event(db: Session, event_id: int) -> CalendarEvent:
    event = db.get(CalendarEvent, event_id)
    if event is None or event.deleted_at is not None:
        raise NotFoundError("Event not found.")
    return event


def list_occurrences(db: Session, start: dt.datetime, end: dt.datetime) -> list[dict[str, Any]]:
    """Every occurrence overlapping [start, end), recurring series expanded."""
    if end <= start:
        raise ValidationError("The end of the range must be after the start.", details=[{"field": "end", "message": "Must be after start."}])
    if end - start > MAX_RANGE:
        raise ValidationError("Choose a range of 100 days or less.", details=[{"field": "end", "message": "Range too long."}])

    stmt = select(CalendarEvent).where(CalendarEvent.deleted_at.is_(None), CalendarEvent.starts_at < end)
    items: list[dict[str, Any]] = []
    for event in db.scalars(stmt):
        for occ_start, occ_end in occurrences(
            event.starts_at, event.ends_at, event.timezone, event.recurrence, event.recurrence_until, start, end
        ):
            items.append(_serialize_occurrence(event, occ_start, occ_end))
    items.sort(key=lambda item: (item["occurrence_start"], item["id"]))
    return items


def find_conflicts(
    db: Session,
    start: dt.datetime,
    end: dt.datetime,
    exclude_id: int | None = None,
) -> list[dict[str, Any]]:
    """Existing occurrences that overlap [start, end)."""
    stmt = select(CalendarEvent).where(
        CalendarEvent.deleted_at.is_(None),
        CalendarEvent.starts_at < end,
        or_(CalendarEvent.recurrence != "none", CalendarEvent.ends_at > start),
    )
    if exclude_id is not None:
        stmt = stmt.where(CalendarEvent.id != exclude_id)
    conflicts: list[dict[str, Any]] = []
    for event in db.scalars(stmt):
        for occ_start, occ_end in occurrences(
            event.starts_at, event.ends_at, event.timezone, event.recurrence, event.recurrence_until, start, end
        ):
            conflicts.append(
                {
                    "event_id": event.id,
                    "title": event.title,
                    "starts_at": occ_start.isoformat(),
                    "ends_at": occ_end.isoformat(),
                }
            )
    return conflicts


def _raise_on_conflicts(conflicts: list[dict[str, Any]]) -> None:
    if conflicts:
        count = len(conflicts)
        raise ConflictError(
            f"This time overlaps with {count} existing event{'s' if count != 1 else ''}. "
            "Review the conflicts, or confirm to save anyway.",
            details=conflicts,
            code="SCHEDULE_CONFLICT",
        )


# --- commands --------------------------------------------------------------

def _log(db: Session, event: CalendarEvent, actor: User, action: str, changes: dict[str, Any]) -> None:
    db.add(
        CalendarEventChange(
            event_id=event.id,
            actor_user_id=actor.id,
            action=action,
            changes_json=json.dumps(changes, sort_keys=True, default=str),
        )
    )


def create_event(db: Session, *, actor: User, data: EventIn) -> CalendarEvent:
    values = normalise(data)
    if data.check_conflicts and not data.confirm_conflicts:
        _raise_on_conflicts(find_conflicts(db, values["starts_at"], values["ends_at"]))
    event = CalendarEvent(**values, created_by=actor.id)
    db.add(event)
    db.flush()
    _log(db, event, actor, "created", {})
    db.commit()
    db.refresh(event)
    return event


def update_event(db: Session, *, actor: User, event: CalendarEvent, patch: dict[str, Any]) -> CalendarEvent:
    new_tz = patch.get("timezone", event.timezone)
    base: dict[str, Any] = {
        "title": event.title,
        "description": event.description,
        "timezone": event.timezone,
        "starts_at": to_local_wall(event.starts_at, event.timezone),
        "ends_at": to_local_wall(event.ends_at, event.timezone),
        "location": event.location,
        "meeting_link": event.meeting_link,
        "attendees": json.loads(event.attendees_json or "[]"),
        "reminders_minutes": json.loads(event.reminders_json or "[]"),
        "recurrence": event.recurrence,
        "recurrence_until": event.recurrence_until,
    }
    if new_tz != event.timezone:
        # Changing only the zone keeps the same instant, so re-express the wall times.
        if "starts_at" not in patch:
            base["starts_at"] = to_local_wall(event.starts_at, new_tz)
        if "ends_at" not in patch:
            base["ends_at"] = to_local_wall(event.ends_at, new_tz)

    data = _validated({**base, **patch})
    values = normalise(data)
    if data.check_conflicts and not data.confirm_conflicts:
        _raise_on_conflicts(find_conflicts(db, values["starts_at"], values["ends_at"], exclude_id=event.id))

    changes: dict[str, Any] = {}
    for attr in TRACKED_FIELDS:
        old, new = getattr(event, attr), values[attr]
        if not _same(attr, old, new):
            changes[attr.removesuffix("_json")] = {"from": _plain(attr, old), "to": _plain(attr, new)}
    if not changes:
        return event

    for attr, value in values.items():
        setattr(event, attr, value)
    action = "rescheduled" if {k for k in changes} & {f.removesuffix("_json") for f in RESCHEDULE_FIELDS} else "updated"
    _log(db, event, actor, action, changes)
    db.commit()
    db.refresh(event)
    return event


def delete_event(db: Session, *, actor: User, event: CalendarEvent) -> None:
    event.deleted_at = utcnow()
    _log(db, event, actor, "deleted", {})
    db.commit()


def event_history(db: Session, event: CalendarEvent) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CalendarEventChange)
        .where(CalendarEventChange.event_id == event.id)
        .order_by(CalendarEventChange.created_at.desc(), CalendarEventChange.id.desc())
    )
    out = []
    for row in rows:
        actor = db.get(User, row.actor_user_id) if row.actor_user_id else None
        out.append(
            {
                "id": row.id,
                "action": row.action,
                "actor": {"id": actor.id, "full_name": actor.full_name} if actor else None,
                "changes": json.loads(row.changes_json or "{}"),
                "created_at": as_utc(row.created_at).isoformat(),
            }
        )
    return out
