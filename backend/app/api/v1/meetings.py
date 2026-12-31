"""Meeting endpoints: records, transcripts, agenda drafts, action items and exports."""

import datetime as dt
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.work import MEETING_STATUSES
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.meetings import ActionItemIn, ActionItemPatch, MeetingIn, MeetingPatch
from app.services.calendar.timeutil import parse_local
from app.services.meetings import service as svc
from app.services.meetings.exports import FORMATS, export_meeting
from app.services.tasks.service import serialize_task
from app.services.users.service import get_settings

router = APIRouter(prefix="/meetings", tags=["meetings"])


def _tz(db: Session, ctx: AuthContext) -> str:
    return get_settings(db, ctx.user).timezone


def _day_bound(value: Optional[str], tz: str, field: str, end: bool = False) -> Optional[dt.datetime]:
    if not value:
        return None
    day = dt.date.fromisoformat(value)
    if end:
        day = day + dt.timedelta(days=1)
    return parse_local(f"{day.isoformat()}T00:00", tz, field)


@router.get("")
def list_meetings(
    q: Optional[str] = Query(None, max_length=120),
    status: Optional[str] = Query(None, max_length=16),
    date_from: Optional[str] = Query(None, alias="from", max_length=10),
    date_to: Optional[str] = Query(None, alias="to", max_length=10),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    if status is not None and status not in MEETING_STATUSES:
        raise ValidationError("Unknown status.", details=[{"field": "status", "message": "Choose a listed status."}])
    tz = _tz(db, ctx)
    try:
        lo = _day_bound(date_from, tz, "from")
        hi = _day_bound(date_to, tz, "to", end=True)
    except ValueError as exc:
        raise ValidationError("Dates must be YYYY-MM-DD.", details=[{"field": "from", "message": "Use YYYY-MM-DD."}]) from exc
    meetings = svc.list_meetings(db, ctx, q=q, status=status, date_from=lo, date_to=hi)
    return {"data": {"items": [svc.serialize_meeting(m, ctx, tz) for m in meetings], "timezone": tz}}


@router.post("", status_code=201)
def create(payload: MeetingIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    meeting = svc.create_meeting(db, ctx, payload, tz)
    return {"data": {"meeting": svc.serialize_meeting(meeting, ctx, tz)}}


@router.get("/action-items/{item_id}")
def get_action_item(item_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    item = svc.get_action_item(db, ctx, item_id)
    return {"data": {"action_item": svc.serialize_action_item(item, tz)}}


@router.patch("/action-items/{item_id}")
def edit_action_item(item_id: int, payload: ActionItemPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    item = svc.get_action_item(db, ctx, item_id)
    item = svc.edit_action_item(db, ctx, item, payload, tz)
    return {"data": {"action_item": svc.serialize_action_item(item, tz)}}


@router.delete("/action-items/{item_id}")
def delete_action_item(item_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    item = svc.get_action_item(db, ctx, item_id)
    svc.delete_action_item(db, ctx, item)
    return {"data": {"status": "deleted"}}


@router.post("/action-items/{item_id}/approve")
def approve_action_item(item_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    item = svc.get_action_item(db, ctx, item_id)
    task = svc.approve_action_item(db, ctx, item, tz)
    return {"data": {"action_item": svc.serialize_action_item(item, tz), "task": serialize_task(task, tz, detail=True)}}


@router.post("/action-items/{item_id}/reject")
def reject_action_item(item_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    item = svc.get_action_item(db, ctx, item_id)
    svc.reject_action_item(db, ctx, item)
    return {"data": {"action_item": svc.serialize_action_item(item, tz)}}


@router.get("/{meeting_id}")
def get_one(meeting_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    meeting = svc.get_meeting(db, ctx, meeting_id)
    return {"data": {"meeting": svc.serialize_meeting(meeting, ctx, tz)}}


@router.patch("/{meeting_id}")
def update(meeting_id: int, payload: MeetingPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    meeting = svc.get_meeting(db, ctx, meeting_id)
    meeting = svc.update_meeting(db, ctx, meeting, payload, tz)
    return {"data": {"meeting": svc.serialize_meeting(meeting, ctx, tz)}}


@router.delete("/{meeting_id}")
def delete(meeting_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    meeting = svc.get_meeting(db, ctx, meeting_id)
    svc.delete_meeting(db, ctx, meeting)
    return {"data": {"status": "deleted"}}


@router.post("/{meeting_id}/transcript")
def upload_transcript(
    meeting_id: int,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    tz = _tz(db, ctx)
    meeting = svc.get_meeting(db, ctx, meeting_id)
    svc.require_manage(ctx)
    # Read one byte past the limit so oversized files are rejected without loading them all.
    data = file.file.read(svc.MAX_TRANSCRIPT_BYTES + 1)
    meeting = svc.store_transcript(db, ctx, meeting, file.filename or "", data)
    return {"data": {"meeting": svc.serialize_meeting(meeting, ctx, tz)}}


@router.post("/{meeting_id}/agenda/draft")
def agenda_draft(meeting_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    meeting = svc.get_meeting(db, ctx, meeting_id)
    return {"data": {"draft": svc.draft_agenda(db, ctx, meeting)}}


@router.post("/{meeting_id}/summary/extract")
def summary_extract(meeting_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """AI extraction arrives in Stage 8. Until then this reports honestly that it is unavailable."""
    svc.get_meeting(db, ctx, meeting_id)
    svc.require_manage(ctx)
    return {
        "data": {
            "status": "unavailable",
            "reason": "AI summary extraction is delivered in Stage 8. Write the summary by hand for now.",
        }
    }


@router.post("/{meeting_id}/action-items", status_code=201)
def add_action_item(meeting_id: int, payload: ActionItemIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    meeting = svc.get_meeting(db, ctx, meeting_id)
    item = svc.add_action_item(db, ctx, meeting, payload, tz)
    return {"data": {"action_item": svc.serialize_action_item(item, tz)}}


@router.get("/{meeting_id}/export")
def export(
    meeting_id: int,
    format: str = Query(..., max_length=8),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> Response:
    if format not in FORMATS:
        raise ValidationError("Choose docx, pdf or xlsx.", details=[{"field": "format", "message": "Choose docx, pdf or xlsx."}])
    svc.require_manage(ctx)
    tz = _tz(db, ctx)
    meeting = svc.get_meeting(db, ctx, meeting_id)
    content, media, filename = export_meeting(meeting, ctx, tz, format)
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )
