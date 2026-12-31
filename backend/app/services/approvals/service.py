"""Approval centre: submit, decide, comment, history. Access follows the approval permissions."""

import datetime as dt
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.dependencies import AuthContext
from app.models.approvals import Approval, ApprovalEvent
from app.models.user import User

TYPES = {
    "meeting_change": "Meeting change",
    "communication": "Communication",
    "stakeholder_request": "Stakeholder request",
    "ai_action": "AI action",
    "document": "Document",
}
STATUSES = ("pending", "approved", "rejected")
DECIDE = "approvals:decide"
SUBMIT = "approvals:submit"


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _is_decider(ctx: AuthContext) -> bool:
    return DECIDE in ctx.permissions


def _visible(ctx: AuthContext, row: Approval) -> bool:
    """Approvers see everything. Everyone else sees only the requests they submitted."""
    return _is_decider(ctx) or row.requester_id == ctx.user.id


def _can_comment(ctx: AuthContext, row: Approval) -> bool:
    return _is_decider(ctx) or row.requester_id == ctx.user.id


def _get(db: Session, ctx: AuthContext, approval_id: int) -> Approval:
    row = db.get(Approval, approval_id)
    # Items the user cannot see look the same as missing ones.
    if row is None or not _visible(ctx, row):
        raise NotFoundError("Approval not found.")
    return row


def submit(db: Session, ctx: AuthContext, approval_type: str, title: str, summary: str) -> Approval:
    if SUBMIT not in ctx.permissions:
        raise PermissionDenied("You do not have permission to submit items for approval.")
    if approval_type not in TYPES:
        raise ValidationError("Choose a valid approval type.")
    title = title.strip()
    if not title:
        raise ValidationError("Give the approval a title.")
    now = _now()
    row = Approval(
        approval_type=approval_type,
        status="pending",
        title=title[:200],
        summary=summary.strip()[:4000],
        requester_id=ctx.user.id,
        requested_at=now,
    )
    db.add(row)
    db.flush()
    db.add(ApprovalEvent(approval_id=row.id, actor_user_id=ctx.user.id, kind="submitted", body="", created_at=now))
    record_audit(db, action="approval.submit", actor_user_id=ctx.user.id, entity_type="approval", entity_id=str(row.id), metadata={"type": approval_type})
    db.commit()
    return row


def list_for(db: Session, ctx: AuthContext, status: Optional[str] = None) -> list[Approval]:
    if status is not None and status not in STATUSES:
        raise ValidationError("Status must be pending, approved or rejected.")
    stmt = select(Approval).order_by(Approval.requested_at.desc(), Approval.id.desc())
    if status:
        stmt = stmt.where(Approval.status == status)
    if not _is_decider(ctx):
        stmt = stmt.where(Approval.requester_id == ctx.user.id)
    return list(db.scalars(stmt))


def get(db: Session, ctx: AuthContext, approval_id: int) -> Approval:
    return _get(db, ctx, approval_id)


def decide(db: Session, ctx: AuthContext, approval_id: int, decision: str, comment: str) -> Approval:
    row = _get(db, ctx, approval_id)
    if not _is_decider(ctx):
        raise PermissionDenied("Only an approver can approve or reject items.")
    if decision not in ("approved", "rejected"):
        raise ValidationError("Decision must be approved or rejected.")
    if row.requester_id == ctx.user.id:
        raise PermissionDenied("You cannot decide on an item you submitted.")
    if row.status != "pending":
        raise ConflictError("This item has already been decided.")
    now = _now()
    row.status = decision
    row.approver_id = ctx.user.id
    row.decided_at = now
    row.decision_comment = comment.strip()[:2000] or None
    db.add(ApprovalEvent(approval_id=row.id, actor_user_id=ctx.user.id, kind=decision, body=comment.strip()[:2000], created_at=now))
    record_audit(db, action=f"approval.{decision}", actor_user_id=ctx.user.id, entity_type="approval", entity_id=str(row.id))
    db.commit()
    return row


def comment(db: Session, ctx: AuthContext, approval_id: int, body: str) -> ApprovalEvent:
    row = _get(db, ctx, approval_id)
    if not _can_comment(ctx, row):
        raise NotFoundError("Approval not found.")
    text = body.strip()
    if not text:
        raise ValidationError("Write a comment first.")
    event = ApprovalEvent(approval_id=row.id, actor_user_id=ctx.user.id, kind="comment", body=text[:2000], created_at=_now())
    db.add(event)
    db.commit()
    return event


def history(db: Session, ctx: AuthContext, approval_id: int) -> list[ApprovalEvent]:
    row = _get(db, ctx, approval_id)
    stmt = select(ApprovalEvent).where(ApprovalEvent.approval_id == row.id).order_by(ApprovalEvent.created_at, ApprovalEvent.id)
    return list(db.scalars(stmt))


def _name(db: Session, user_id: Optional[int]) -> Optional[str]:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    return user.full_name if user else None


def serialize(db: Session, row: Approval) -> dict[str, Any]:
    return {
        "id": row.id,
        "type": row.approval_type,
        "type_label": TYPES.get(row.approval_type, row.approval_type),
        "status": row.status,
        "title": row.title,
        "summary": row.summary,
        "requester": _name(db, row.requester_id),
        "approver": _name(db, row.approver_id),
        "requested_at": row.requested_at.isoformat() if row.requested_at else None,
        "decided_at": row.decided_at.isoformat() if row.decided_at else None,
        "decision_comment": row.decision_comment,
    }


def serialize_event(db: Session, event: ApprovalEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "kind": event.kind,
        "body": event.body,
        "actor": _name(db, event.actor_user_id),
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
