"""Document Studio assistance: draft a section, rewrite, fix grammar, or summarise.

Returns a suggestion only. Nothing is saved: the user reviews it and applies it in the editor,
and the normal save creates the version. Figures and addresses must match the source exactly.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.dependencies import AuthContext
from app.models.documents import Document
from app.services.ai import service as ai_service
from app.services.ai.provider import Provider
from app.services.ai.wording import _check_figures

MAX_SOURCE = 6000
MAX_OUTPUT = 8000
MAX_INSTRUCTION = 1000

ACTIONS: dict[str, str] = {
    "draft": "Write a section for this document that follows the instruction. Use only facts from the instruction and the document text.",
    "rewrite": "Rewrite the document for clarity and concision. Keep every fact, figure, name, date and address exactly as written. Add nothing.",
    "grammar": "Correct grammar, spelling and punctuation only. Keep the same words where possible, meaning, and facts.",
    "summarize": "Summarise the document in at most five sentences. Use only facts that appear in it.",
}

BASE_RULE = (
    "You edit business documents. Use only information in the source text. Never invent facts, names, dates, "
    "figures, or addresses. Keep the document's light markup: '# ' headings, '## ' subheadings and '- ' bullets. "
    'Reply with JSON only, in this shape: {"text": string}.'
)


def make_validator(source: str):
    def validate(raw: dict[str, Any]) -> dict[str, str]:
        text = raw.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("no text")
        text = text.strip()[:MAX_OUTPUT]
        _check_figures(source, text)
        return {"text": text}

    return validate


def run_document_assist(
    db: Session, ctx: AuthContext, doc: Document, action: str, instruction: str, provider: Provider | None = None
) -> dict[str, Any]:
    if action not in ACTIONS:
        raise ValueError("unknown action")
    content = (doc.content or "").strip()
    instruction = (instruction or "").strip()[:MAX_INSTRUCTION]
    if action == "draft":
        if not instruction:
            return {"status": "unavailable", "reason": "Describe what the section should say first.", "code": "no_instruction"}
        source = "\n\n".join(part for part in (instruction, content) if part)
        user = f"INSTRUCTION:\n{instruction}\n\nDOCUMENT SO FAR:\n{content[:MAX_SOURCE]}"
    else:
        if not content:
            return {"status": "unavailable", "reason": "Write or paste some text first. There is nothing to work on yet.", "code": "no_source"}
        source = content
        user = f"DOCUMENT:\n{content[:MAX_SOURCE]}"
    system = f"{BASE_RULE} {ACTIONS[action]}"
    result = ai_service.run_action(db, ctx, f"document.{action}", system, user, make_validator(source[: MAX_SOURCE + MAX_INSTRUCTION]), provider=provider)
    if result["status"] == "completed":
        result["data"] = {"action": action, "suggestion": result["data"]["text"], "note": "Suggestion only. Review it, then apply it to the document."}
    return result
