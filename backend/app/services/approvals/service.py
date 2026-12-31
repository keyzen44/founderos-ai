"""Approval centre: submit, decide, comment, history. Access follows the approval permissions.

Two types change a record when approved: a meeting change (updates the meeting) and a document
(marks it released). The other types are recorded only. The change and the decision are saved
together, so a failed change leaves the request pending."""

import datetime as dt
import json
from typing import Any, Optional

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.dependencies import AuthContext
from app.models.approvals import Approval, ApprovalEvent
from app.models.user import User
from app.services.documents.service import get_document
from app.services.meetings.service import _parse_start, apply_meeting_patch, get_meeting
from app.services.users.service import get_settings

TYPES = {
    "meeting_change": "Meeting change",
    "communication": "Communication",
    "stakeholder_request": "Stakeholder request",
    "ai_action": "AI action",
    "document": "Document",
}
TARGET_FOR_TYPE = {"meeting_change": "meeting", "document": "document"}
MEETING_FIELDS = ("title", "starts_at", "location")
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


def _get(db: Session, ctx: AuthContext, approval_id: int) -> Approval:
    row = db.get(Approval, approval_id)
    # Items the user cannot see look the same as missing ones.
    if row is None or not _visible(ctx, row):
        raise NotFoundError("Approval not found.")
    return row


def _check_target(db: Session, ctx: AuthContext, approval_type: str, target_type: Optional[str],
                  target_id: Optional[int], changes: Optional[dict[str, str]]) -> tuple[Optional[str], Optional[int], Optional[str]]:
    """Validate what the request is about. The submitter must be able to see the target."""
    expected = TARGET_FOR_TYPE.get(approval_type)
    if expected is None:
        if target_type or target_id is not None or changes:
            raise ValidationError("This type does not change a record, so it takes no target or changes.")
        return None, None, None
    if target_type != expected or not isinstance(target_id, int):
        raise ValidationError(f"Choose the {expected} this request is about.")
    if expected == "document":
        if changes:
            raise ValidationError("A document request does not take changes. Approving it releases the document.")
        get_document(db, ctx, target_id)  # NotFoundError if missing or not visible
        return "document", target_id, None

    if not changes:
        raise ValidationError("Describe the change to the meeting.")
    unknown = sorted(set(changes) - set(MEETING_FIELDS))
    if unknown:
        raise ValidationError(f"A meeting change can only set: {', '.join(MEETING_FIELDS)}.")
    if "title" in changes and not changes["title"].strip():
        raise ValidationError("The new title cannot be empty.")
    if "starts_at" in changes:
        _parse_start(changes["starts_at"], get_settings(db, ctx.user).timezone)  # raises if not a valid date and time
    get_meeting(db, ctx, target_id)  # NotFoundError if missing, deleted or not visible
    return "meeting", target_id, json.dumps(changes, sort_keys=True)


def submit(db: Session, ctx: AuthContext, approval_type: str, title: str, summary: str,
           target_type: Optional[str] = None, target_id: Optional[int] = None,
           changes: Optional[dict[str, str]] = None) -> Approval:
    if SUBMIT not in ctx.permissions:
        raise PermissionDenied("You do not have permission to submit items for approval.")
    if approval_type not in TYPES:
        raise ValidationError("Choose a valid approval type.")
    title = title.strip()
    if not title:
        raise ValidationError("Give the approval a title.")
    target_type, target_id, change_json = _check_target(db, ctx, approval_type, target_type, target_id, changes)
    now = _now()
    row = Approval(
        approval_type=approval_type,
        status="pending",
        title=title[:200],
        summary=summary.strip()[:4000],
        requester_id=ctx.user.id,
        requested_at=now,
        target_type=target_type,
        target_id=target_id,
        change_json=change_json,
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


def _apply_meeting_change(db: Session, ctx: AuthContext, row: Approval) -> str:
    meeting = get_meeting(db, ctx, row.target_id)  # the meeting may have been deleted since the request
    changes = json.loads(row.change_json or "{}")
    try:
        from app.schemas.meetings import MeetingPatch

        patch = MeetingPatch(**changes)
    except PydanticValidationError as exc:
        raise ValidationError("The requested change is not valid any more. Submit a new request.") from exc
    apply_meeting_patch(db, ctx, meeting, patch, get_settings(db, ctx.user).timezone)
    return f"Changed the meeting: {', '.join(sorted(changes))}."


def _apply_document_release(db: Session, ctx: AuthContext, row: Approval, now: dt.datetime) -> str:
    doc = get_document(db, ctx, row.target_id)
    doc.released_at = now
    doc.released_by = ctx.user.id
    return f"Released the document '{doc.title}'."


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
    applied_note: Optional[str] = None
    try:
        if decision == "approved" and row.approval_type == "meeting_change":
            applied_note = _apply_meeting_change(db, ctx, row)
        elif decision == "approved" and row.approval_type == "document":
            applied_note = _apply_document_release(db, ctx, row, now)
        row.status = decision
        row.approver_id = ctx.user.id
        row.decided_at = now
        row.decision_comment = comment.strip()[:2000] or None
        db.add(ApprovalEvent(approval_id=row.id, actor_user_id=ctx.user.id, kind=decision, body=comment.strip()[:2000], created_at=now))
        if applied_note:
            row.applied_at = now
            db.add(ApprovalEvent(approval_id=row.id, actor_user_id=ctx.user.id, kind="applied", body=applied_note, created_at=now))
        record_audit(db, action=f"approval.{decision}", actor_user_id=ctx.user.id, entity_type="approval", entity_id=str(row.id),
                     metadata={"applied": bool(applied_note)})
        db.commit()
    except Exception:
        db.rollback()  # the change and the decision are saved together, or not at all
        raise
    return row


def comment(db: Session, ctx: AuthContext, approval_id: int, body: str) -> ApprovalEvent:
    row = _get(db, ctx, approval_id)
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
    target = {"type": row.target_type, "id": row.target_id} if row.target_type else None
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
        "target": target,
        "changes": json.loads(row.change_json) if row.change_json else None,
        "applied_at": row.applied_at.isoformat() if row.applied_at else None,
    }


def serialize_event(db: Session, event: ApprovalEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "kind": event.kind,
        "body": event.body,
        "actor": _name(db, event.actor_user_id),
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
