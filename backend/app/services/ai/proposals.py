"""Proposed actions. An AI proposal is stored and shown to the user. Nothing runs until the user
confirms it, and confirmation re-checks the user's permission and re-validates the payload.
"""

import datetime as dt
import json
from typing import Any, Callable

from pydantic import BaseModel, ValidationError as PydanticError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.core.time import utcnow
from app.dependencies import AuthContext
from app.models.ai import AIProposal
from app.schemas.calendar import EventIn
from app.schemas.tasks import TaskIn

PROPOSAL_TTL = dt.timedelta(hours=24)


def _create_task(db: Session, ctx: AuthContext, data: TaskIn) -> str:
    from app.services.tasks.service import create_task

    task = create_task(db, actor=ctx.user, data=data, tz="UTC")
    return f"task:{task.id}"


def _create_event(db: Session, ctx: AuthContext, data: EventIn) -> str:
    from app.services.calendar.service import create_event

    event = create_event(db, actor=ctx.user, data=data)
    return f"event:{event.id}"


# Allowlist. Each action names its schema, the permission it needs, and its executor.
ACTIONS: dict[str, dict[str, Any]] = {
    "task.create": {"schema": TaskIn, "permission": "tasks:manage", "execute": _create_task, "label": "Create a task"},
    "calendar.create_event": {"schema": EventIn, "permission": "calendar:manage", "execute": _create_event, "label": "Add a calendar event"},
}


def _check_action(action: str) -> dict[str, Any]:
    spec = ACTIONS.get(action)
    if spec is None:
        raise ValidationError("That action is not available to the assistant.", details=[{"field": "action", "message": "Choose a listed action."}])
    return spec


def _validate_payload(spec: dict[str, Any], payload: dict[str, Any]) -> BaseModel:
    try:
        return spec["schema"].model_validate(payload)
    except PydanticError as exc:
        details = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
        raise ValidationError("The proposed details are not valid.", details=details) from exc


def propose(db: Session, ctx: AuthContext, action: str, payload: dict[str, Any]) -> AIProposal:
    spec = _check_action(action)
    if spec["permission"] not in ctx.permissions:
        raise PermissionDenied("You do not have permission for this action.")
    _validate_payload(spec, payload)
    row = AIProposal(user_id=ctx.user.id, action=action, payload=json.dumps(payload), status="pending")
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _mine(db: Session, ctx: AuthContext, proposal_id: int) -> AIProposal:
    row = db.scalar(select(AIProposal).where(AIProposal.id == proposal_id, AIProposal.user_id == ctx.user.id))
    if row is None:
        raise NotFoundError("Proposal not found.")
    return row


def list_pending(db: Session, ctx: AuthContext) -> list[AIProposal]:
    return list(db.scalars(select(AIProposal).where(AIProposal.user_id == ctx.user.id, AIProposal.status == "pending").order_by(AIProposal.created_at.desc())))


def reject(db: Session, ctx: AuthContext, proposal_id: int) -> AIProposal:
    row = _mine(db, ctx, proposal_id)
    if row.status != "pending":
        raise ValidationError("This proposal is already decided.", details=[{"field": "id", "message": "Already decided."}])
    row.status = "rejected"
    row.decided_at = utcnow()
    db.commit()
    return row


def confirm(db: Session, ctx: AuthContext, proposal_id: int) -> AIProposal:
    row = _mine(db, ctx, proposal_id)
    if row.status != "pending":
        raise ValidationError("This proposal is already decided.", details=[{"field": "id", "message": "Already decided."}])
    created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=dt.timezone.utc)
    if utcnow() - created > PROPOSAL_TTL:
        row.status = "rejected"
        row.decided_at = utcnow()
        db.commit()
        raise ValidationError("This proposal expired. Ask the assistant to propose it again.", details=[{"field": "id", "message": "Expired."}])
    spec = _check_action(row.action)
    if spec["permission"] not in ctx.permissions:
        raise PermissionDenied("You no longer have permission for this action.")
    data = _validate_payload(spec, json.loads(row.payload))
    try:
        result = spec["execute"](db, ctx, data)
        row.status = "confirmed"
        row.result = result[:200]
    except Exception:
        db.rollback()
        row = _mine(db, ctx, proposal_id)
        row.status = "failed"
        row.result = "The action could not be completed."
    row.decided_at = utcnow()
    db.commit()
    return row


def serialize(row: AIProposal) -> dict[str, Any]:
    spec = ACTIONS.get(row.action, {})
    return {
        "id": row.id,
        "action": row.action,
        "label": spec.get("label", row.action),
        "details": json.loads(row.payload),
        "status": row.status,
        "result": row.result,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
