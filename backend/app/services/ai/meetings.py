"""Meeting summary extraction. Returns a draft for the user to review. It saves nothing."""

from typing import Any

from sqlalchemy.orm import Session

from app.dependencies import AuthContext
from app.models.meetings import Meeting
from app.services.ai import service as ai_service
from app.services.ai.provider import Provider

MAX_SOURCE_CHARS = 12000
MAX_DECISIONS = 10
MAX_ACTIONS = 15

SYSTEM = (
    "You extract facts from meeting notes. Use only what the text states. "
    "Do not infer, guess, or add figures. If something is not stated, leave it out. "
    'Reply with JSON only, in this shape: {"summary": string, "decisions": [string], '
    '"action_items": [{"title": string, "owner": string, "due": string}]}. '
    "Use an empty string for owner or due when the text does not give one."
)


def _clean(value: Any, limit: int) -> str:
    """Text from the model. Null means nothing was stated; numbers and similar are kept as text."""
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        raise ValueError("expected text")
    return value.strip()[:limit]


def validate_extraction(raw: dict[str, Any]) -> dict[str, Any]:
    summary = _clean(raw.get("summary"), 1000)
    decisions_raw = raw.get("decisions") or []
    actions_raw = raw.get("action_items") or []
    if not isinstance(decisions_raw, list) or not isinstance(actions_raw, list):
        raise ValueError("lists expected")
    decisions = [_clean(d, 300) for d in decisions_raw if isinstance(d, str) and d.strip()][:MAX_DECISIONS]
    actions = []
    for item in actions_raw[:MAX_ACTIONS]:
        if not isinstance(item, dict):
            continue
        title = _clean(item.get("title"), 200)
        if not title:
            continue
        actions.append({"title": title, "owner": _clean(item.get("owner"), 100), "due": _clean(item.get("due"), 40)})
    return {"summary": summary, "decisions": decisions, "action_items": actions}


def extract_summary(db: Session, ctx: AuthContext, meeting: Meeting, provider: Provider | None = None) -> dict[str, Any]:
    source = (meeting.transcript or meeting.notes or "").strip()
    if not source:
        return {"status": "unavailable", "reason": "Add meeting notes or a transcript first. There is nothing to summarise yet.", "code": "no_source"}
    user_text = f"Meeting title: {meeting.title[:200]}\n\nMEETING TEXT:\n{source[:MAX_SOURCE_CHARS]}"
    return ai_service.run_action(db, ctx, "meetings.summary_extract", SYSTEM, user_text, validate_extraction, provider=provider)
