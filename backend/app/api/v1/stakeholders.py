"""Stakeholder, project, request and attention endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.work import REQUEST_STATUSES
from app.core.errors import ValidationError
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.stakeholders import CommunicationIn, NoteIn, ProjectIn, ProjectPatch, RequestIn, RequestPatch, RespondIn, StakeholderIn, StakeholderPatch
from app.services.attention.service import build_attention
from app.services.stakeholders import service as svc
from app.services.users.service import get_settings

stakeholders_router = APIRouter(prefix="/stakeholders", tags=["stakeholders"])
requests_router = APIRouter(prefix="/stakeholder-requests", tags=["stakeholders"])
projects_router = APIRouter(prefix="/projects", tags=["stakeholders"])
attention_router = APIRouter(prefix="/attention", tags=["attention"])


def _tz(db: Session, ctx: AuthContext) -> str:
    return get_settings(db, ctx.user).timezone


def _stakeholder_out(s) -> dict:
    return svc.serialize_stakeholder(s)


# --- projects ----------------------------------------------------------------

@projects_router.get("")
def list_projects(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    svc.require_read(ctx)
    return {"data": {"items": [svc.serialize_project(p) for p in svc.list_projects(db)]}}


@projects_router.post("", status_code=201)
def create_project(payload: ProjectIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"project": svc.serialize_project(svc.create_project(db, ctx, payload))}}


@projects_router.patch("/{project_id}")
def update_project(project_id: int, payload: ProjectPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"project": svc.serialize_project(svc.update_project(db, ctx, project_id, payload))}}


# --- stakeholders ------------------------------------------------------------

@stakeholders_router.get("")
def list_stakeholders(
    q: Optional[str] = Query(None, max_length=120),
    category: Optional[str] = Query(None, max_length=24),
    project_id: Optional[int] = Query(None),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    items = svc.list_stakeholders(db, ctx, q=q, category=category, project_id=project_id)
    return {"data": {"items": [_stakeholder_out(s) for s in items]}}


@stakeholders_router.post("", status_code=201)
def create_stakeholder(payload: StakeholderIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"stakeholder": _stakeholder_out(svc.create_stakeholder(db, ctx, payload))}}


@stakeholders_router.get("/{stakeholder_id}")
def get_stakeholder(stakeholder_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"stakeholder": _stakeholder_out(svc.get_stakeholder(db, ctx, stakeholder_id))}}


@stakeholders_router.patch("/{stakeholder_id}")
def update_stakeholder(stakeholder_id: int, payload: StakeholderPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"stakeholder": _stakeholder_out(svc.update_stakeholder(db, ctx, stakeholder_id, payload))}}


@stakeholders_router.delete("/{stakeholder_id}")
def delete_stakeholder(stakeholder_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    svc.delete_stakeholder(db, ctx, stakeholder_id)
    return {"data": {"status": "deleted"}}


@stakeholders_router.post("/{stakeholder_id}/notes", status_code=201)
def add_note(stakeholder_id: int, payload: NoteIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    note = svc.add_note(db, ctx, stakeholder_id, payload)
    return {"data": {"note": {"id": note.id, "body": note.body, "created_at": note.created_at.isoformat()}}}


@stakeholders_router.post("/{stakeholder_id}/communications", status_code=201)
def add_communication(stakeholder_id: int, payload: CommunicationIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    comm = svc.add_communication(db, ctx, stakeholder_id, payload, tz)
    return {"data": {"communication": {"id": comm.id, "channel": comm.channel, "summary": comm.summary, "occurred_at": comm.occurred_at.isoformat()}}}


@stakeholders_router.get("/{stakeholder_id}/timeline")
def timeline(stakeholder_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    return {"data": {"items": svc.timeline(db, ctx, stakeholder_id, tz)}}


@stakeholders_router.post("/{stakeholder_id}/requests", status_code=201)
def create_request(stakeholder_id: int, payload: RequestIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    req = svc.create_request(db, ctx, stakeholder_id, payload, tz)
    return {"data": {"request": svc.serialize_request(req, tz)}}


# --- requests ----------------------------------------------------------------

@requests_router.get("")
def list_requests(
    status: Optional[str] = Query(None, max_length=24),
    stakeholder_id: Optional[int] = Query(None),
    mine: bool = Query(False),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    if status is not None and status not in REQUEST_STATUSES:
        raise ValidationError("Unknown status.", details=[{"field": "status", "message": "Choose a listed status."}])
    tz = _tz(db, ctx)
    items = svc.list_requests(db, ctx, status=status, stakeholder_id=stakeholder_id, mine=mine)
    return {"data": {"items": [svc.serialize_request(r, tz) for r in items], "timezone": tz}}


@requests_router.patch("/{request_id}")
def update_request(request_id: int, payload: RequestPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    req = svc.update_request(db, ctx, request_id, payload, tz)
    return {"data": {"request": svc.serialize_request(req, tz)}}


@requests_router.post("/{request_id}/respond")
def respond(request_id: int, payload: RespondIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    req = svc.respond_to_request(db, ctx, request_id, payload.response)
    return {"data": {"request": svc.serialize_request(req, tz)}}


# --- attention ---------------------------------------------------------------

@attention_router.get("")
def attention(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    svc.require_read(ctx)
    items = build_attention(db, ctx)
    counts = {"high": 0, "medium": 0, "low": 0}
    for i in items:
        counts[i["severity"]] += 1
    return {"data": {"items": items, "counts": counts, "total": len(items)}}
