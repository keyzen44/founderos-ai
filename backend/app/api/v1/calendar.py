"""Calendar endpoints. Times are wall-clock values in the event's IANA zone."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, require_permission
from app.models import CalendarEvent
from app.schemas.calendar import EventIn, EventPatch
from app.services.calendar.service import (
    create_event,
    delete_event,
    event_history,
    get_event,
    list_occurrences,
    serialize_event,
    update_event,
)
from app.services.calendar.timeutil import parse_local
from app.services.users.service import get_settings

router = APIRouter(prefix="/calendar", tags=["calendar"])


def _user_tz(db: Session, ctx: AuthContext) -> str:
    return get_settings(db, ctx.user).timezone


@router.get("/events")
def list_events(
    start: str = Query(..., min_length=1, max_length=40),
    end: str = Query(..., min_length=1, max_length=40),
    ctx: AuthContext = Depends(require_permission("calendar:read")),
    db: Session = Depends(get_db),
) -> dict:
    tz = _user_tz(db, ctx)
    items = list_occurrences(db, parse_local(start, tz, "start"), parse_local(end, tz, "end"))
    return {"data": {"items": items, "timezone": tz}}


@router.post("/events", status_code=201)
def create(
    payload: EventIn,
    ctx: AuthContext = Depends(require_permission("calendar:manage")),
    db: Session = Depends(get_db),
) -> dict:
    event = create_event(db, actor=ctx.user, data=payload)
    return {"data": {"event": serialize_event(event)}}


@router.get("/events/{event_id}")
def read(
    event_id: int,
    ctx: AuthContext = Depends(require_permission("calendar:read")),
    db: Session = Depends(get_db),
) -> dict:
    return {"data": {"event": serialize_event(get_event(db, event_id))}}


@router.patch("/events/{event_id}")
def update(
    event_id: int,
    payload: EventPatch,
    ctx: AuthContext = Depends(require_permission("calendar:manage")),
    db: Session = Depends(get_db),
) -> dict:
    event = get_event(db, event_id)
    updated = update_event(db, actor=ctx.user, event=event, patch=payload.model_dump(exclude_unset=True))
    return {"data": {"event": serialize_event(updated)}}


@router.delete("/events/{event_id}")
def remove(
    event_id: int,
    ctx: AuthContext = Depends(require_permission("calendar:manage")),
    db: Session = Depends(get_db),
) -> dict:
    delete_event(db, actor=ctx.user, event=get_event(db, event_id))
    return {"data": {"status": "deleted"}}


@router.get("/events/{event_id}/history")
def history(
    event_id: int,
    ctx: AuthContext = Depends(require_permission("calendar:read")),
    db: Session = Depends(get_db),
) -> dict:
    return {"data": {"items": event_history(db, get_event(db, event_id))}}
