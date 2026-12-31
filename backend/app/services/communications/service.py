"""Email drafts: drafting, versions, confirmation. Nothing here sends mail."""

import json
import re
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.dependencies import AuthContext
from app.models import EmailDraft, EmailDraftVersion
from app.schemas.communications import EmailIn, EmailPatch
from app.services.communications import templates as T

DRAFT = "communications:draft"
DECIDE = "approvals:decide"
AI_ACTIONS = {
    "proofread": "Proofreading",
    "grammar": "Grammar check",
    "improve_tone": "Tone improvement",
    "rewrite": "Rewriting",
    "summarize": "Summarising",
}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def require_drafter(ctx: AuthContext) -> None:
    if DRAFT not in ctx.permissions:
        raise PermissionDenied("You do not have permission to draft emails.")


def get_draft(db: Session, ctx: AuthContext, draft_id: int) -> EmailDraft:
    require_drafter(ctx)
    draft = db.scalar(select(EmailDraft).where(EmailDraft.id == draft_id, EmailDraft.deleted_at.is_(None)))
    if draft is None:
        raise NotFoundError("Draft not found.")
    return draft


def list_drafts(db: Session, ctx: AuthContext, *, status: Optional[str], kind: Optional[str]) -> list[EmailDraft]:
    require_drafter(ctx)
    stmt = select(EmailDraft).where(EmailDraft.deleted_at.is_(None))
    if status:
        stmt = stmt.where(EmailDraft.status == status)
    if kind:
        stmt = stmt.where(EmailDraft.kind == kind)
    return list(db.scalars(stmt.order_by(EmailDraft.updated_at.desc(), EmailDraft.id.desc())))


def _snapshot(db: Session, draft: EmailDraft, ctx: AuthContext, note: str) -> None:
    number = len(draft.versions) + 1
    db.add(
        EmailDraftVersion(
            draft_id=draft.id,
            version_no=number,
            subject=draft.subject,
            recipient=draft.recipient,
            body=draft.body,
            tone=draft.tone,
            note=note[:200],
            created_by=ctx.user.id,
        )
    )


def _check_recipient(value: str) -> str:
    value = value.strip()
    if value and not EMAIL_RE.match(value):
        raise ValidationError("Enter a valid email address.", details=[{"field": "recipient", "message": "Enter a valid email address."}])
    return value


def serialize(draft: EmailDraft) -> dict[str, Any]:
    return {
        "id": draft.id,
        "kind": draft.kind,
        "kind_label": draft.kind.replace("_", " ").capitalize(),
        "tone": draft.tone,
        "subject": draft.subject,
        "recipient": draft.recipient,
        "body": draft.body,
        "fields": json.loads(draft.fields or "{}"),
        "status": draft.status,
        "author": {"id": draft.author.id, "full_name": draft.author.full_name} if draft.author else None,
        "confirmed_at": as_utc(draft.confirmed_at).isoformat() if draft.confirmed_at else None,
        "updated_at": as_utc(draft.updated_at).isoformat() if draft.updated_at else None,
        "versions": [
            {"version_no": v.version_no, "subject": v.subject, "tone": v.tone, "note": v.note, "created_at": as_utc(v.created_at).isoformat() if v.created_at else None}
            for v in draft.versions
        ],
        "send_status": "not_sent_by_app",
        "send_note": "FounderOS does not send email. Copy this draft into your own mail client to send it.",
        "ai_actions": [{"key": k, "label": label, "status": "available", "reason": "Suggests wording only. Nothing is saved or sent."} for k, label in AI_ACTIONS.items()],
    }


def create_draft(db: Session, ctx: AuthContext, data: EmailIn) -> EmailDraft:
    require_drafter(ctx)
    fields = T.validate(data.kind, data.tone, data.fields)
    subject, body = T.render(data.kind, data.tone, fields)
    draft = EmailDraft(
        kind=data.kind,
        tone=data.tone,
        subject=subject,
        recipient=_check_recipient(data.recipient),
        body=body,
        fields=json.dumps(fields),
        status="draft",
        created_by=ctx.user.id,
    )
    db.add(draft)
    db.flush()
    _snapshot(db, draft, ctx, "Created")
    db.commit()
    db.refresh(draft)
    return draft


def update_draft(db: Session, ctx: AuthContext, draft: EmailDraft, patch: EmailPatch) -> EmailDraft:
    require_drafter(ctx)
    if draft.status == "confirmed":
        raise ConflictError("A confirmed email cannot be edited. Create a new draft instead.")
    fields = patch.model_dump(exclude_unset=True)
    changed_note = []
    if "fields" in fields or "tone" in fields:
        # Re-render from the facts. This replaces manual wording, so say so in the history.
        new_tone = fields.get("tone") or draft.tone
        new_fields = T.validate(draft.kind, new_tone, fields["fields"] if fields.get("fields") is not None else json.loads(draft.fields))
        subject, body = T.render(draft.kind, new_tone, new_fields)
        draft.tone, draft.fields, draft.subject, draft.body = new_tone, json.dumps(new_fields), subject, body
        changed_note.append("Re-rendered from details")
    if "subject" in fields and fields["subject"] is not None:
        draft.subject = fields["subject"].strip()
        changed_note.append("Subject edited")
    if "body" in fields and fields["body"] is not None:
        draft.body = fields["body"]
        changed_note.append("Body edited")
    if "recipient" in fields and fields["recipient"] is not None:
        draft.recipient = _check_recipient(fields["recipient"])
        changed_note.append("Recipient edited")
    if changed_note:
        _snapshot(db, draft, ctx, "; ".join(changed_note))
    db.commit()
    db.refresh(draft)
    return draft


def confirm(db: Session, ctx: AuthContext, draft: EmailDraft, data_confirm: bool) -> EmailDraft:
    """Record the human decision to send. The app still does not send anything."""
    require_drafter(ctx)
    if not data_confirm:
        raise ValidationError("Confirm the draft to continue.", details=[{"field": "confirm", "message": "Tick to confirm."}])
    if draft.created_by != ctx.user.id and DECIDE not in ctx.permissions:
        raise PermissionDenied("Only the author or the founder can confirm this draft.")
    if draft.status == "confirmed":
        raise ConflictError("This draft is already confirmed.")
    if not draft.recipient or not EMAIL_RE.match(draft.recipient):
        raise ValidationError("Add a valid recipient before confirming.", details=[{"field": "recipient", "message": "Add a valid recipient."}])
    if not draft.body.strip() or not draft.subject.strip():
        raise ValidationError("The subject and body cannot be empty.")
    draft.status = "confirmed"
    draft.confirmed_by = ctx.user.id
    draft.confirmed_at = utcnow()
    _snapshot(db, draft, ctx, "Confirmed for sending")
    db.commit()
    db.refresh(draft)
    return draft


def delete_draft(db: Session, ctx: AuthContext, draft: EmailDraft) -> None:
    require_drafter(ctx)
    if draft.status == "confirmed":
        raise ConflictError("Confirmed drafts are kept for the record.")
    if draft.created_by != ctx.user.id and DECIDE not in ctx.permissions:
        raise PermissionDenied("Only the author or the founder can delete this draft.")
    draft.deleted_at = utcnow()
    db.commit()


def subject_options(db: Session, ctx: AuthContext, draft: EmailDraft) -> list[str]:
    require_drafter(ctx)
    fields = json.loads(draft.fields or "{}")
    return T.subject_options(draft.kind, fields)
