"""Email wording tools. They return a suggestion for the user to read. They never save, send, or
replace the draft; the user copies what they want back into the draft themselves.

Guard: every number, date-like token and email address in the original must survive into the
suggestion. A suggestion that drops or changes a figure is rejected, so nothing is invented.
"""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.dependencies import AuthContext
from app.models.communications import EmailDraft
from app.services.ai import service as ai_service
from app.services.ai.provider import AIUnavailable, Provider

MAX_TEXT = 5000
TOKEN_RE = re.compile(r"[\w.+-]*\d[\w.+/:-]*|[\w.+-]+@[\w-]+\.[\w.-]+")

ACTIONS: dict[str, str] = {
    "proofread": "Correct spelling and punctuation only. Do not change wording, meaning, or facts.",
    "grammar": "Correct grammar only. Keep the same words where possible, meaning, and facts.",
    "improve_tone": "Adjust the tone to match the requested tone. Keep every fact, figure, name, date and address exactly as written.",
    "rewrite": "Rewrite for clarity and concision. Keep every fact, figure, name, date and address exactly as written. Add nothing.",
    "summarize": "Summarise the email in at most three sentences. Use only facts that appear in it.",
}

BASE_RULE = (
    "You edit emails. Use only information in the email text. Never invent facts, names, dates, "
    "figures, or addresses. Reply with JSON only, in this shape: {\"text\": string}."
)


def _tokens(text: str) -> set[str]:
    return {t.strip(".,;:").lower() for t in TOKEN_RE.findall(text) if t.strip(".,;:")}


def _check_figures(original: str, suggestion: str) -> None:
    """Figures and addresses must match exactly in both directions: none dropped, none added."""
    before, after = _tokens(original), _tokens(suggestion)
    changed = sorted((before ^ after))
    if changed:
        raise ValueError("figures changed: " + ", ".join(changed[:5]))


def make_validator(original: str):
    def validate(raw: dict[str, Any]) -> dict[str, str]:
        text = raw.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("no text")
        text = text.strip()[:MAX_TEXT]
        _check_figures(original, text)
        return {"text": text}

    return validate


def run_wording(db: Session, ctx: AuthContext, draft: EmailDraft, action: str, provider: Provider | None = None) -> dict[str, Any]:
    if action not in ACTIONS:
        raise ValueError("unknown action")
    source = (draft.body or "").strip()
    if not source:
        return {"status": "unavailable", "reason": "Write the email first. There is no text to work on yet.", "code": "no_source"}
    system = f"{BASE_RULE} {ACTIONS[action]}"
    user = f"Requested tone: {draft.tone}\n\nEMAIL:\n{source[:MAX_TEXT]}"
    if action == "summarize":
        user = f"EMAIL:\n{source[:MAX_TEXT]}"
    result = ai_service.run_action(db, ctx, f"email.{action}", system, user, make_validator(source), provider=provider)
    if result["status"] == "completed":
        result["data"] = {"action": action, "suggestion": result["data"]["text"], "note": "Suggestion only. Copy what you want into the draft."}
    return result
