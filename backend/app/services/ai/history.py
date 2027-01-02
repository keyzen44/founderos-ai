"""The user's assistant history: AI runs and the outcomes of suggestions they decided on.

Built from the existing action log and proposal table. Prompts, model output and suggested text
are never returned here, only the action name, the outcome, and a short reason.
"""

import datetime as dt
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.dependencies import AuthContext
from app.models.ai import AIActionLog, AIProposal
from app.services.ai.proposals import ACTIONS as PROPOSAL_ACTIONS, PROPOSAL_TTL

MAX_ITEMS = 50
FETCH = 200

RUN_LABELS = {
    "meetings.summary_extract": "Meeting summary draft",
    "assist.tasks": "Task suggestions",
    "assist.calendar": "Calendar suggestion",
    "research.summary": "Research summary",
}
RUN_PREFIX_LABELS = {"email.": "Email wording", "document.": "Document help"}

RUN_OUTCOMES = {
    "completed": ("Suggestion ready", "success"),
    "unavailable": ("Unavailable", "neutral"),
    "timeout": ("Timed out", "warning"),
    "invalid_output": ("Rejected by checks", "warning"),
}
PROPOSAL_OUTCOMES = {
    "confirmed": ("Done", "success"),
    "rejected": ("Dismissed", "neutral"),
    "failed": ("Could not be completed", "danger"),
}

_REF = re.compile(r"^(task|event):(\d+)$")


def _label_for_run(action: str) -> str | None:
    if action == "dashboard.briefing":
        return None
    if action in RUN_LABELS:
        return RUN_LABELS[action]
    for prefix, label in RUN_PREFIX_LABELS.items():
        if action.startswith(prefix):
            return label
    return None


def _aware(value: dt.datetime | None) -> dt.datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def _proposal_item(row: AIProposal) -> dict[str, Any]:
    spec = PROPOSAL_ACTIONS.get(row.action, {})
    label = spec.get("label", "Suggested action")
    if row.status == "pending":
        created = _aware(row.created_at)
        expired = created is not None and utcnow() - created > PROPOSAL_TTL
        outcome, tone, detail = ("Expired", "neutral", "Ask the assistant again if you still need it.") if expired else ("Waiting for you", "indigo", "")
    elif row.status == "confirmed":
        outcome, tone = PROPOSAL_OUTCOMES["confirmed"]
        match = _REF.match(row.result or "")
        detail = f"{'Task' if match and match.group(1) == 'task' else 'Event'} #{match.group(2)} was created." if match else ""
    else:
        outcome, tone = PROPOSAL_OUTCOMES.get(row.status, ("Decided", "neutral"))
        detail = row.result if row.status == "failed" else ""
    return {
        "id": f"proposal-{row.id}",
        "kind": "suggestion",
        "label": label,
        "outcome": outcome,
        "tone": tone,
        "detail": detail,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _run_item(row: AIActionLog, label: str) -> dict[str, Any]:
    outcome, tone = RUN_OUTCOMES.get(row.status, ("Failed", "danger"))
    detail = "" if row.status == "completed" else (row.reason or "")
    return {
        "id": f"run-{row.id}",
        "kind": "run",
        "label": label,
        "outcome": outcome,
        "tone": tone,
        "detail": detail,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def list_history(db: Session, ctx: AuthContext) -> list[dict[str, Any]]:
    runs = db.scalars(
        select(AIActionLog).where(AIActionLog.user_id == ctx.user.id).order_by(AIActionLog.created_at.desc(), AIActionLog.id.desc()).limit(FETCH)
    )
    items: list[tuple[dt.datetime, dict[str, Any]]] = []
    for row in runs:
        label = _label_for_run(row.action)
        if label is None:
            continue  # settings changes and the automatic dashboard briefing stay out: the user did not ask for them
        items.append((_aware(row.created_at) or dt.datetime.min.replace(tzinfo=dt.timezone.utc), _run_item(row, label)))
    proposals = db.scalars(
        select(AIProposal).where(AIProposal.user_id == ctx.user.id).order_by(AIProposal.created_at.desc(), AIProposal.id.desc()).limit(FETCH)
    )
    for row in proposals:
        items.append((_aware(row.created_at) or dt.datetime.min.replace(tzinfo=dt.timezone.utc), _proposal_item(row)))
    items.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in items[:MAX_ITEMS]]
