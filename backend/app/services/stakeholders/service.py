"""Stakeholder records, projects, notes, communications, requests and the activity timeline.

Access
- ``stakeholders:read`` (founder, assistant): everything in this module.
- ``stakeholders:manage``: create and edit records and requests.
- ``stakeholder_requests:respond`` (team members): see and answer only the
  requests assigned to them. They never see the stakeholder list.
"""

import datetime as dt
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.core.work import REQUEST_CLOSED
from app.dependencies import AuthContext
from app.models import Project, Stakeholder, StakeholderCommunication, StakeholderNote, StakeholderRequest, User
from app.schemas.stakeholders import CommunicationIn, NoteIn, ProjectIn, ProjectPatch, RequestIn, RequestPatch, StakeholderIn, StakeholderPatch
from app.services.calendar.timeutil import parse_local, to_local_wall

READ = "stakeholders:read"
MANAGE = "stakeholders:manage"
RESPOND = "stakeholder_requests:respond"


# --- access ------------------------------------------------------------------

def require_read(ctx: AuthContext) -> None:
    if READ not in ctx.permissions:
        raise PermissionDenied("You do not have permission to view stakeholders.")


def require_manage(ctx: AuthContext) -> None:
    if MANAGE not in ctx.permissions:
        raise PermissionDenied("You do not have permission to change stakeholder records.")


def _user_or_none(db: Session, user_id: Optional[int], field: str) -> Optional[int]:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise ValidationError("Choose an active team member.", details=[{"field": field, "message": "Choose an active team member."}])
    return user.id


def _project_or_none(db: Session, project_id: Optional[int]) -> Optional[int]:
    if project_id is None:
        return None
    project = db.get(Project, project_id)
    if project is None or project.deleted_at is not None:
        raise ValidationError("That project does not exist.", details=[{"field": "project_id", "message": "Unknown project."}])
    return project.id


def _get_stakeholder(db: Session, stakeholder_id: int) -> Stakeholder:
    stakeholder = db.get(Stakeholder, stakeholder_id)
    if stakeholder is None or stakeholder.deleted_at is not None:
        raise NotFoundError("Stakeholder not found.")
    return stakeholder


def _parse(value: Optional[str], tz: str, field: str) -> Optional[dt.datetime]:
    if value is None or not value.strip():
        return None
    return parse_local(value, tz, field)


# --- serialisation -----------------------------------------------------------

def serialize_project(project: Project) -> dict[str, Any]:
    return {"id": project.id, "name": project.name, "description": project.description, "status": project.status}


def serialize_stakeholder(s: Stakeholder) -> dict[str, Any]:
    return {
        "id": s.id,
        "name": s.name,
        "organization": s.organization,
        "role_title": s.role_title,
        "email": s.email,
        "category": s.category,
        "project": {"id": s.project.id, "name": s.project.name} if s.project else None,
        "owner": {"id": s.owner.id, "full_name": s.owner.full_name} if s.owner else None,
        "last_contact_at": as_utc(s.last_contact_at).isoformat() if s.last_contact_at else None,
        "is_active": s.is_active,
    }


def serialize_request(r: StakeholderRequest, tz: str, now: Optional[dt.datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    due = as_utc(r.due_at)
    return {
        "id": r.id,
        "stakeholder": {"id": r.stakeholder.id, "name": r.stakeholder.name},
        "title": r.title,
        "description": r.description,
        "direction": r.direction,
        "status": r.status,
        "due_at": due.isoformat() if due else None,
        "due_local": to_local_wall(r.due_at, tz) if r.due_at else None,
        "is_overdue": bool(due and due < now and r.status not in REQUEST_CLOSED),
        "assignee": {"id": r.assignee.id, "full_name": r.assignee.full_name} if r.assignee else None,
        "response": r.response,
        "responded_at": as_utc(r.responded_at).isoformat() if r.responded_at else None,
    }


# --- projects ----------------------------------------------------------------

def list_projects(db: Session) -> list[Project]:
    return list(db.scalars(select(Project).where(Project.deleted_at.is_(None)).order_by(Project.name)))


def create_project(db: Session, ctx: AuthContext, data: ProjectIn) -> Project:
    require_manage(ctx)
    project = Project(name=data.name, description=data.description, status=data.status)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, ctx: AuthContext, project_id: int, patch: ProjectPatch) -> Project:
    require_manage(ctx)
    project = db.get(Project, project_id)
    if project is None or project.deleted_at is not None:
        raise NotFoundError("Project not found.")
    for key, value in patch.model_dump(exclude_unset=True).items():
        if value is None and key in ("name", "status"):
            continue
        setattr(project, key, value if value is not None else "")
    db.commit()
    db.refresh(project)
    return project


# --- stakeholders ------------------------------------------------------------

def list_stakeholders(db: Session, ctx: AuthContext, *, q: Optional[str], category: Optional[str], project_id: Optional[int]) -> list[Stakeholder]:
    require_read(ctx)
    stmt = select(Stakeholder).where(Stakeholder.deleted_at.is_(None))
    if category:
        stmt = stmt.where(Stakeholder.category == category)
    if project_id is not None:
        stmt = stmt.where(Stakeholder.project_id == project_id)
    if q:
        needle = f"%{q.replace('%', '').replace('_', '')}%"
        stmt = stmt.where(
            Stakeholder.name.ilike(needle) | Stakeholder.organization.ilike(needle) | Stakeholder.role_title.ilike(needle)
        )
    return list(db.scalars(stmt.order_by(Stakeholder.name)))


def get_stakeholder(db: Session, ctx: AuthContext, stakeholder_id: int) -> Stakeholder:
    require_read(ctx)
    return _get_stakeholder(db, stakeholder_id)


def create_stakeholder(db: Session, ctx: AuthContext, data: StakeholderIn) -> Stakeholder:
    require_manage(ctx)
    stakeholder = Stakeholder(
        name=data.name,
        organization=data.organization.strip(),
        role_title=data.role_title.strip(),
        email=data.email,
        category=data.category,
        project_id=_project_or_none(db, data.project_id),
        owner_id=_user_or_none(db, data.owner_id, "owner_id"),
    )
    db.add(stakeholder)
    db.commit()
    db.refresh(stakeholder)
    return stakeholder


def update_stakeholder(db: Session, ctx: AuthContext, stakeholder_id: int, patch: StakeholderPatch) -> Stakeholder:
    require_manage(ctx)
    stakeholder = _get_stakeholder(db, stakeholder_id)
    fields = patch.model_dump(exclude_unset=True)
    if "project_id" in fields:
        stakeholder.project_id = _project_or_none(db, fields.pop("project_id"))
    if "owner_id" in fields:
        stakeholder.owner_id = _user_or_none(db, fields.pop("owner_id"), "owner_id")
    for key, value in fields.items():
        if value is None:
            if key in ("name", "category", "is_active"):
                continue
            value = ""
        setattr(stakeholder, key, value)
    db.commit()
    db.refresh(stakeholder)
    return stakeholder


def delete_stakeholder(db: Session, ctx: AuthContext, stakeholder_id: int) -> None:
    require_manage(ctx)
    stakeholder = _get_stakeholder(db, stakeholder_id)
    stakeholder.deleted_at = utcnow()
    stakeholder.is_active = False
    db.commit()


def add_note(db: Session, ctx: AuthContext, stakeholder_id: int, data: NoteIn) -> StakeholderNote:
    require_manage(ctx)
    stakeholder = _get_stakeholder(db, stakeholder_id)
    note = StakeholderNote(stakeholder_id=stakeholder.id, author_id=ctx.user.id, body=data.body)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def add_communication(db: Session, ctx: AuthContext, stakeholder_id: int, data: CommunicationIn, tz: str) -> StakeholderCommunication:
    require_manage(ctx)
    stakeholder = _get_stakeholder(db, stakeholder_id)
    occurred = _parse(data.occurred_at, tz, "occurred_at") or utcnow()
    comm = StakeholderCommunication(
        stakeholder_id=stakeholder.id,
        channel=data.channel,
        summary=data.summary,
        occurred_at=occurred,
        logged_by=ctx.user.id,
    )
    db.add(comm)
    last = as_utc(stakeholder.last_contact_at)
    if last is None or as_utc(occurred) > last:
        stakeholder.last_contact_at = occurred
    db.commit()
    db.refresh(comm)
    return comm


def timeline(db: Session, ctx: AuthContext, stakeholder_id: int, tz: str) -> list[dict[str, Any]]:
    """Newest first. Built from the records themselves, so it can't drift from them."""
    require_read(ctx)
    stakeholder = _get_stakeholder(db, stakeholder_id)
    events: list[dict[str, Any]] = [
        {"kind": "created", "at": as_utc(stakeholder.created_at), "text": f"Added {stakeholder.name}", "actor": None},
    ]
    for n in db.scalars(select(StakeholderNote).where(StakeholderNote.stakeholder_id == stakeholder.id)):
        events.append({"kind": "note", "at": as_utc(n.created_at), "text": n.body, "actor": n.author.full_name if n.author else None})
    for c in db.scalars(select(StakeholderCommunication).where(StakeholderCommunication.stakeholder_id == stakeholder.id)):
        events.append({"kind": f"communication:{c.channel}", "at": as_utc(c.occurred_at), "text": c.summary, "actor": None})
    for r in db.scalars(select(StakeholderRequest).where(StakeholderRequest.stakeholder_id == stakeholder.id)):
        events.append({"kind": "request", "at": as_utc(r.created_at), "text": f"Request: {r.title}", "actor": None})
        if r.responded_at:
            events.append({"kind": "response", "at": as_utc(r.responded_at), "text": f"Responded to: {r.title}", "actor": r.assignee.full_name if r.assignee else None})
    events.sort(key=lambda e: e["at"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc), reverse=True)
    for e in events:
        e["at"] = e["at"].isoformat() if e["at"] else None
    return events


# --- requests ----------------------------------------------------------------

def _request_scope(ctx: AuthContext) -> list:
    if READ in ctx.permissions:
        return []
    if RESPOND in ctx.permissions:
        return [StakeholderRequest.assignee_id == ctx.user.id]
    raise PermissionDenied("You do not have permission to view requests.")


def list_requests(db: Session, ctx: AuthContext, *, status: Optional[str], stakeholder_id: Optional[int], mine: bool) -> list[StakeholderRequest]:
    stmt = select(StakeholderRequest).where(*_request_scope(ctx))
    if mine:
        stmt = stmt.where(StakeholderRequest.assignee_id == ctx.user.id)
    if status:
        stmt = stmt.where(StakeholderRequest.status == status)
    if stakeholder_id is not None:
        stmt = stmt.where(StakeholderRequest.stakeholder_id == stakeholder_id)
    return list(db.scalars(stmt.order_by(StakeholderRequest.due_at.is_(None), StakeholderRequest.due_at, StakeholderRequest.id)))


def _visible_request(db: Session, ctx: AuthContext, request_id: int) -> StakeholderRequest:
    scope = _request_scope(ctx)
    req = db.scalar(select(StakeholderRequest).where(StakeholderRequest.id == request_id, *scope))
    if req is None:
        raise NotFoundError("Request not found.")
    return req


def create_request(db: Session, ctx: AuthContext, stakeholder_id: int, data: RequestIn, tz: str) -> StakeholderRequest:
    require_manage(ctx)
    stakeholder = _get_stakeholder(db, stakeholder_id)
    status = data.status or ("awaiting_response" if data.direction == "outgoing" else "open")
    if status == "responded":
        raise ValidationError("A new request cannot already be responded to.", details=[{"field": "status", "message": "Choose open, awaiting response or closed."}])
    req = StakeholderRequest(
        stakeholder_id=stakeholder.id,
        title=data.title,
        description=data.description,
        direction=data.direction,
        status=status,
        due_at=_parse(data.due_at, tz, "due_at"),
        assignee_id=_user_or_none(db, data.assignee_id, "assignee_id"),
        created_by=ctx.user.id,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


def update_request(db: Session, ctx: AuthContext, request_id: int, patch: RequestPatch, tz: str) -> StakeholderRequest:
    require_manage(ctx)
    req = _visible_request(db, ctx, request_id)
    fields = patch.model_dump(exclude_unset=True)
    if "due_at" in fields:
        req.due_at = _parse(fields.pop("due_at"), tz, "due_at")
    if "assignee_id" in fields:
        req.assignee_id = _user_or_none(db, fields.pop("assignee_id"), "assignee_id")
    if "status" in fields and fields["status"] == "responded":
        raise ValidationError("Responses are recorded with the respond action.", details=[{"field": "status", "message": "Use the respond action."}])
    for key, value in fields.items():
        if value is None and key in ("title", "status"):
            continue
        setattr(req, key, value if value is not None else "")
    db.commit()
    db.refresh(req)
    return req


def respond_to_request(db: Session, ctx: AuthContext, request_id: int, text: str) -> StakeholderRequest:
    """Record a response. Allowed for the assignee (with respond permission) or a manager."""
    req = _visible_request(db, ctx, request_id)
    if MANAGE not in ctx.permissions and req.assignee_id != ctx.user.id:
        raise PermissionDenied("Only the assigned person can respond to this request.")
    if req.status == "closed":
        raise ConflictError("This request is closed.")
    req.response = text
    req.responded_at = utcnow()
    req.status = "responded"
    db.commit()
    db.refresh(req)
    return req

