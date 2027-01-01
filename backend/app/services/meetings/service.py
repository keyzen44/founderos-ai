"""Meeting records: visibility, validation, notes, transcripts, agenda drafts and action items.

Visibility rules
- ``meetings:manage`` (founder, assistant): every meeting.
- ``meetings:read`` only (team members): meetings where they own an approved
  action item. They see the title, time, agenda and their own actions, never
  notes, transcripts or the summary.
"""

import datetime as dt
import io
import json
from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.core.work import OPEN_STATUSES
from app.dependencies import AuthContext
from app.models import CalendarEvent, Meeting, MeetingActionItem, Stakeholder, StakeholderRequest, Task, User
from app.schemas.meetings import ActionItemIn, ActionItemPatch, MeetingIn, MeetingPatch
from app.schemas.tasks import TaskIn
from app.services.calendar.timeutil import parse_local, to_local_wall
from app.services.tasks.service import create_task

MAX_TRANSCRIPT_BYTES = 10 * 1024 * 1024
TRANSCRIPT_EXTENSIONS = (".txt", ".docx")
MANAGE = "meetings:manage"
READ = "meetings:read"
DECIDE = "approvals:decide"
REQUEST_RESPOND = "stakeholder_requests:respond"
STAKEHOLDER_READ = "stakeholders:read"


# --- scope -------------------------------------------------------------------

def can_manage(ctx: AuthContext) -> bool:
    return MANAGE in ctx.permissions


def _scope(ctx: AuthContext) -> list:
    base = [Meeting.deleted_at.is_(None)]
    if can_manage(ctx):
        return base
    if READ in ctx.permissions:
        owned = select(MeetingActionItem.meeting_id).where(
            MeetingActionItem.owner_id == ctx.user.id, MeetingActionItem.status == "approved"
        )
        return base + [Meeting.id.in_(owned)]
    raise PermissionDenied("You do not have permission to view meetings.")


def get_meeting(db: Session, ctx: AuthContext, meeting_id: int) -> Meeting:
    meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id, *_scope(ctx)))
    if meeting is None:
        raise NotFoundError("Meeting not found.")
    return meeting


def require_manage(ctx: AuthContext) -> None:
    if not can_manage(ctx):
        raise PermissionDenied("Only the founder or assistant can change meeting records.")


def get_action_item(db: Session, ctx: AuthContext, item_id: int) -> MeetingActionItem:
    item = db.get(MeetingActionItem, item_id)
    if item is None:
        raise NotFoundError("Action item not found.")
    # Visibility follows the parent meeting.
    get_meeting(db, ctx, item.meeting_id)
    return item


# --- helpers -----------------------------------------------------------------

def _json_list(raw: str) -> list[str]:
    try:
        value = json.loads(raw or "[]")
    except ValueError:
        return []
    return [str(v) for v in value] if isinstance(value, list) else []


def _check_user(db: Session, user_id: Optional[int], field: str) -> Optional[int]:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise ValidationError("Choose an active team member.", details=[{"field": field, "message": "Choose an active team member."}])
    return user.id


def _parse_start(value: Optional[str], tz: str) -> Optional[dt.datetime]:
    if value is None or not value.strip():
        return None
    return parse_local(value, tz, "starts_at")


def _stakeholders(db: Session, ids: list[int]) -> list[Stakeholder]:
    if not ids:
        return []
    found = list(db.scalars(select(Stakeholder).where(Stakeholder.id.in_(ids), Stakeholder.deleted_at.is_(None))))
    if len({s.id for s in found}) != len(set(ids)):
        raise ValidationError("One or more stakeholders could not be found.", details=[{"field": "stakeholder_ids", "message": "Unknown stakeholder."}])
    return found


def _check_event(db: Session, event_id: Optional[int]) -> Optional[int]:
    if event_id is None:
        return None
    if db.get(CalendarEvent, event_id) is None:
        raise ValidationError("That calendar event does not exist.", details=[{"field": "calendar_event_id", "message": "Unknown event."}])
    return event_id


# --- serialisation -----------------------------------------------------------

def serialize_action_item(item: MeetingActionItem, tz: str) -> dict[str, Any]:
    return {
        "id": item.id,
        "meeting_id": item.meeting_id,
        "title": item.title,
        "owner": {"id": item.owner.id, "full_name": item.owner.full_name} if item.owner else None,
        "due_at": as_utc(item.due_at).isoformat() if item.due_at else None,
        "due_local": to_local_wall(item.due_at, tz) if item.due_at else None,
        "priority": item.priority,
        "status": item.status,
        "task_id": item.task_id,
    }


def serialize_meeting(meeting: Meeting, ctx: AuthContext, tz: str) -> dict[str, Any]:
    full = can_manage(ctx)
    items = meeting.action_items if full else [
        i for i in meeting.action_items if i.status == "approved" and i.owner_id == ctx.user.id
    ]
    data: dict[str, Any] = {
        "id": meeting.id,
        "title": meeting.title,
        "status": meeting.status,
        "starts_at": as_utc(meeting.starts_at).isoformat() if meeting.starts_at else None,
        "starts_local": to_local_wall(meeting.starts_at, meeting.timezone or tz) if meeting.starts_at else None,
        "timezone": meeting.timezone,
        "location": meeting.location,
        "calendar_event_id": meeting.calendar_event_id,
        "agenda": meeting.agenda,
        "action_items": [serialize_action_item(i, tz) for i in items],
        "updated_at": as_utc(meeting.updated_at).isoformat() if meeting.updated_at else None,
    }
    if full:
        data.update(
            {
                "attendees": _json_list(meeting.attendees),
                "stakeholders": [{"id": s.id, "name": s.name} for s in meeting.stakeholders],
                "notes": meeting.notes,
                "summary": meeting.summary,
                "transcript_filename": meeting.transcript_filename,
                "has_transcript": bool(meeting.transcript),
                "summary_status": "unavailable",
                "summary_reason": "AI summary extraction is delivered in Stage 8. Write the summary by hand for now.",
            }
        )
    return data


# --- queries -----------------------------------------------------------------

def list_meetings(
    db: Session,
    ctx: AuthContext,
    *,
    q: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[dt.datetime] = None,
    date_to: Optional[dt.datetime] = None,
) -> list[Meeting]:
    stmt = select(Meeting).where(*_scope(ctx))
    if status:
        stmt = stmt.where(Meeting.status == status)
    if date_from is not None:
        stmt = stmt.where(Meeting.starts_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(Meeting.starts_at < date_to)
    if q:
        needle = f"%{q.replace('%', '').replace('_', '')}%"
        # Team members search only what they are allowed to read.
        cols = [Meeting.title, Meeting.agenda] if not can_manage(ctx) else [Meeting.title, Meeting.agenda, Meeting.notes, Meeting.transcript, Meeting.summary]
        stmt = stmt.where(or_(*[c.ilike(needle) for c in cols]))
    return list(db.scalars(stmt.order_by(Meeting.starts_at.is_(None), Meeting.starts_at, Meeting.id)))


# --- writes ------------------------------------------------------------------

def create_meeting(db: Session, ctx: AuthContext, data: MeetingIn, tz: str) -> Meeting:
    require_manage(ctx)
    zone = data.timezone or tz
    meeting = Meeting(
        title=data.title,
        status=data.status,
        starts_at=_parse_start(data.starts_at, zone),
        timezone=zone,
        location=data.location.strip(),
        attendees=json.dumps(data.attendees),
        calendar_event_id=_check_event(db, data.calendar_event_id),
        agenda=data.agenda,
        notes=data.notes,
        created_by=ctx.user.id,
    )
    meeting.stakeholders = _stakeholders(db, data.stakeholder_ids)
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


def update_meeting(db: Session, ctx: AuthContext, meeting: Meeting, patch: MeetingPatch, tz: str) -> Meeting:
    apply_meeting_patch(db, ctx, meeting, patch, tz)
    db.commit()
    db.refresh(meeting)
    return meeting


def apply_meeting_patch(db: Session, ctx: AuthContext, meeting: Meeting, patch: MeetingPatch, tz: str) -> Meeting:
    """Change the meeting in the session without committing. Callers commit (or roll back) with their own change."""
    require_manage(ctx)
    fields = patch.model_dump(exclude_unset=True)
    if "timezone" in fields and fields["timezone"] is None:
        fields.pop("timezone")
    zone = fields.get("timezone") or meeting.timezone or tz
    if "starts_at" in fields:
        meeting.starts_at = _parse_start(fields.pop("starts_at"), zone)
    if "calendar_event_id" in fields:
        meeting.calendar_event_id = _check_event(db, fields.pop("calendar_event_id"))
    if "stakeholder_ids" in fields:
        ids = fields.pop("stakeholder_ids") or []
        meeting.stakeholders = _stakeholders(db, ids)
    if "attendees" in fields:
        meeting.attendees = json.dumps(fields.pop("attendees") or [])
    if "location" in fields:
        meeting.location = (fields.pop("location") or "").strip()
    fields.pop("timezone", None)
    for key, value in fields.items():
        if value is None:
            if key in ("title", "status"):
                continue  # required fields keep their current value
            value = ""  # text fields are stored as empty strings, never NULL
        setattr(meeting, key, value)
    meeting.timezone = zone
    return meeting


def delete_meeting(db: Session, ctx: AuthContext, meeting: Meeting) -> None:
    require_manage(ctx)
    meeting.deleted_at = utcnow()
    db.commit()


# --- transcript --------------------------------------------------------------

def store_transcript(db: Session, ctx: AuthContext, meeting: Meeting, filename: str, data: bytes) -> Meeting:
    require_manage(ctx)
    name = (filename or "").strip()
    lower = name.lower()
    if not lower.endswith(TRANSCRIPT_EXTENSIONS):
        raise ValidationError("Upload a .txt or .docx transcript.", details=[{"field": "file", "message": "Unsupported file type."}])
    if len(data) > MAX_TRANSCRIPT_BYTES:
        raise AppError("The transcript is larger than 10 MB.", code="FILE_TOO_LARGE", status_code=413)
    if lower.endswith(".txt"):
        text = data.decode("utf-8-sig", errors="replace")
    else:
        from docx import Document  # local import keeps startup light

        try:
            document = Document(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001 - any parse failure is a bad upload
            raise ValidationError("Could not read this Word file.", details=[{"field": "file", "message": "Not a valid .docx file."}]) from exc
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        text = "\n".join(parts)
    text = text.replace("\x00", "").strip()
    if not text:
        raise ValidationError("The file has no text to save.", details=[{"field": "file", "message": "Empty file."}])
    meeting.transcript = text
    meeting.transcript_filename = name[:255]
    db.commit()
    db.refresh(meeting)
    return meeting


# --- agenda ------------------------------------------------------------------

def draft_agenda(db: Session, ctx: AuthContext, meeting: Meeting) -> str:
    """Build a draft agenda from data already in the system. Nothing is saved."""
    require_manage(ctx)
    lines = [f"Agenda: {meeting.title}"]
    if meeting.starts_at:
        lines.append(f"When: {to_local_wall(meeting.starts_at, meeting.timezone)} ({meeting.timezone})")
    lines.append("")

    approved_task_ids = [i.task_id for i in meeting.action_items if i.status == "approved" and i.task_id]
    open_tasks = []
    if approved_task_ids:
        open_tasks = list(
            db.scalars(
                select(Task).where(Task.id.in_(approved_task_ids), Task.status.in_(OPEN_STATUSES), Task.deleted_at.is_(None))
            )
        )
    lines.append("1. Review open actions")
    lines += [f"   - {t.title}" + (f" (owner: {t.assignee.full_name})" if t.assignee else "") for t in open_tasks] or ["   - None open"]

    stakeholder_ids = [s.id for s in meeting.stakeholders]
    requests = []
    if stakeholder_ids:
        requests = list(
            db.scalars(
                select(StakeholderRequest).where(
                    StakeholderRequest.stakeholder_id.in_(stakeholder_ids),
                    StakeholderRequest.status.in_(("open", "awaiting_response")),
                )
            )
        )
    lines.append("2. Stakeholder requests")
    lines += [f"   - {r.stakeholder.name}: {r.title}" for r in requests] or ["   - None open"]

    proposed = [i for i in meeting.action_items if i.status == "proposed"]
    section = 3
    if proposed:
        lines.append(f"{section}. Action items to confirm")
        lines += [f"   - {i.title}" for i in proposed]
        section += 1
    lines.append(f"{section}. Discussion topics")
    lines.append("   - ")
    return "\n".join(lines) + "\n"


# --- action items ------------------------------------------------------------

def add_action_item(db: Session, ctx: AuthContext, meeting: Meeting, data: ActionItemIn, tz: str) -> MeetingActionItem:
    require_manage(ctx)
    item = MeetingActionItem(
        meeting_id=meeting.id,
        title=data.title,
        owner_id=_check_user(db, data.owner_id, "owner_id"),
        due_at=_parse_start(data.due_at, tz),
        priority=data.priority,
        status="proposed",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def edit_action_item(db: Session, ctx: AuthContext, item: MeetingActionItem, patch: ActionItemPatch, tz: str) -> MeetingActionItem:
    require_manage(ctx)
    if item.status != "proposed":
        raise ConflictError("This action has already been decided and can no longer be edited.")
    fields = patch.model_dump(exclude_unset=True)
    if "title" in fields and fields["title"] is not None:
        item.title = fields["title"]
    if "owner_id" in fields:
        item.owner_id = _check_user(db, fields["owner_id"], "owner_id")
    if "due_at" in fields:
        item.due_at = _parse_start(fields["due_at"], tz)
    if "priority" in fields and fields["priority"] is not None:
        item.priority = fields["priority"]
    db.commit()
    db.refresh(item)
    return item


def delete_action_item(db: Session, ctx: AuthContext, item: MeetingActionItem) -> None:
    require_manage(ctx)
    if item.status != "proposed":
        raise ConflictError("Decided actions are kept for the record.")
    db.delete(item)
    db.commit()


def approve_action_item(db: Session, ctx: AuthContext, item: MeetingActionItem, tz: str) -> Task:
    """Convert a proposed action into a real task. Only an approver may do this."""
    if DECIDE not in ctx.permissions:
        raise PermissionDenied("Only the founder can approve actions into tasks.")
    if item.status != "proposed":
        raise ConflictError("This action has already been decided.")
    meeting = db.get(Meeting, item.meeting_id)
    data = TaskIn(
        title=item.title,
        description=f"From meeting: {meeting.title}" if meeting else "",
        priority=item.priority,
        assignee_id=item.owner_id,
        due_at=to_local_wall(item.due_at, tz) if item.due_at else None,
    )
    task = create_task(db, actor=ctx.user, data=data, tz=tz)
    item.status = "approved"
    item.task_id = task.id
    item.decided_by = ctx.user.id
    item.decided_at = utcnow()
    db.commit()
    db.refresh(item)
    return task


def reject_action_item(db: Session, ctx: AuthContext, item: MeetingActionItem) -> None:
    if DECIDE not in ctx.permissions:
        raise PermissionDenied("Only the founder can decide on proposed actions.")
    if item.status != "proposed":
        raise ConflictError("This action has already been decided.")
    item.status = "rejected"
    item.decided_by = ctx.user.id
    item.decided_at = utcnow()
    db.commit()
