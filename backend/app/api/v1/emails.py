"""Email draft endpoints. The API never sends mail; confirmation only records intent."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.work import EMAIL_KINDS, EMAIL_STATUSES
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.communications import ConfirmIn, EmailIn, EmailPatch
from app.services.ai.wording import run_wording
from app.services.communications import service as svc
from app.services.communications.templates import FIELD_LABELS, KINDS, TONES, required_fields

router = APIRouter(prefix="/emails", tags=["emails"])


@router.get("/catalogue")
def catalogue(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    svc.require_drafter(ctx)
    return {
        "data": {
            "kinds": [
                {"key": k, "label": k.replace("_", " ").capitalize(), "required": list(required_fields(k))}
                for k in EMAIL_KINDS
            ],
            "tones": list(TONES.keys()),
            "field_labels": FIELD_LABELS,
        }
    }


@router.get("")
def list_all(
    status: Optional[str] = Query(None, max_length=16),
    kind: Optional[str] = Query(None, max_length=24),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    if status is not None and status not in EMAIL_STATUSES:
        raise ValidationError("Unknown status.", details=[{"field": "status", "message": "Choose a listed status."}])
    if kind is not None and kind not in KINDS:
        raise ValidationError("Unknown email type.", details=[{"field": "kind", "message": "Choose a listed type."}])
    drafts = svc.list_drafts(db, ctx, status=status, kind=kind)
    return {"data": {"items": [svc.serialize(d) for d in drafts]}}


@router.post("", status_code=201)
def create(payload: EmailIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"draft": svc.serialize(svc.create_draft(db, ctx, payload))}}


@router.get("/{draft_id}")
def get_one(draft_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"draft": svc.serialize(svc.get_draft(db, ctx, draft_id))}}


@router.patch("/{draft_id}")
def update(draft_id: int, payload: EmailPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    draft = svc.get_draft(db, ctx, draft_id)
    return {"data": {"draft": svc.serialize(svc.update_draft(db, ctx, draft, payload))}}


@router.delete("/{draft_id}")
def delete(draft_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    draft = svc.get_draft(db, ctx, draft_id)
    svc.delete_draft(db, ctx, draft)
    return {"data": {"status": "deleted"}}


@router.post("/{draft_id}/confirm")
def confirm(draft_id: int, payload: ConfirmIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    draft = svc.get_draft(db, ctx, draft_id)
    return {"data": {"draft": svc.serialize(svc.confirm(db, ctx, draft, payload.confirm))}}


@router.post("/{draft_id}/subject-options")
def subject_options(draft_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    draft = svc.get_draft(db, ctx, draft_id)
    return {"data": {"options": svc.subject_options(db, ctx, draft)}}


@router.post("/{draft_id}/ai/{action}")
def ai_action(draft_id: int, action: str, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Wording suggestion from the model. Nothing is saved or sent; the user applies it themselves."""
    draft = svc.get_draft(db, ctx, draft_id)
    if action not in svc.AI_ACTIONS:
        raise ValidationError("Unknown action.", details=[{"field": "action", "message": "Choose a listed action."}])
    return {"data": run_wording(db, ctx, draft, action)}
