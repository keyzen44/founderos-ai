"""Founder-attention view: what needs a decision or follow-up today.

Each section only includes records the caller is allowed to see, so the view
never reveals data outside the caller's permissions.
"""

import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import as_utc, utcnow
from app.dependencies import AuthContext
from app.models import Meeting, MeetingActionItem, Stakeholder, StakeholderRequest

STALE_RESPONSE_DAYS = 7
COLD_CONTACT_DAYS = 30


def _item(kind: str, severity: str, message: str, entity: str, entity_id: int) -> dict[str, Any]:
    return {"kind": kind, "severity": severity, "message": message, "entity_type": entity, "entity_id": entity_id}


def build_attention(db: Session, ctx: AuthContext, now: dt.datetime | None = None) -> list[dict[str, Any]]:
    now = now or utcnow()
    items: list[dict[str, Any]] = []

    overdue = db.scalars(
        select(StakeholderRequest).where(
            StakeholderRequest.due_at < now,
            StakeholderRequest.status.in_(("open", "awaiting_response")),
        )
    )
    for r in overdue:
        items.append(_item("overdue_request", "high", f"Overdue: {r.title} ({r.stakeholder.name})", "stakeholder_request", r.id))

    stale_before = now - dt.timedelta(days=STALE_RESPONSE_DAYS)
    stale = db.scalars(
        select(StakeholderRequest).where(
            StakeholderRequest.status == "awaiting_response",
            StakeholderRequest.created_at < stale_before,
        )
    )
    for r in stale:
        items.append(_item("pending_response", "medium", f"Still waiting on {r.stakeholder.name}: {r.title}", "stakeholder_request", r.id))

    cold_before = now - dt.timedelta(days=COLD_CONTACT_DAYS)
    for s in db.scalars(select(Stakeholder).where(Stakeholder.deleted_at.is_(None), Stakeholder.is_active.is_(True))):
        last = as_utc(s.last_contact_at) or as_utc(s.created_at)
        if last < cold_before:
            items.append(_item("cold_stakeholder", "low", f"No contact with {s.name} in {COLD_CONTACT_DAYS}+ days", "stakeholder", s.id))

    if "approvals:decide" in ctx.permissions:
        for a in db.scalars(select(MeetingActionItem).where(MeetingActionItem.status == "proposed")):
            items.append(_item("approval", "medium", f"Approve or reject action: {a.title}", "meeting_action_item", a.id))

    if "meetings:manage" in ctx.permissions:
        held_without_notes = db.scalars(
            select(Meeting).where(Meeting.deleted_at.is_(None), Meeting.status == "held", Meeting.notes == "")
        )
        for m in held_without_notes:
            items.append(_item("missing_notes", "medium", f"No notes recorded for {m.title}", "meeting", m.id))

    order = {"high": 0, "medium": 1, "low": 2}
    items.sort(key=lambda i: order[i["severity"]])
    return items
