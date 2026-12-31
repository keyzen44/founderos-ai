"""Research summaries. Only the user's own notes and sources are sent, and no figure may be added."""

from typing import Any

from sqlalchemy.orm import Session

from app.dependencies import AuthContext
from app.services.ai import service as ai_service
from app.services.ai.briefing import make_validator
from app.services.ai.provider import Provider
from app.services.research.service import get_report

SYSTEM = (
    "You summarise a research note and its sources. Use only the text provided. Do not add figures, names or claims, "
    "and do not say anything is verified. At most four sentences. Reply with JSON only: {\"text\": string}."
)


def summarise(db: Session, ctx: AuthContext, report_id: int, provider: Provider | None = None) -> dict[str, Any]:
    report = get_report(db, ctx, report_id)
    lines = [report.body or ""]
    for s in report.sources:
        lines.append(f"Source: {s.title} | {s.publisher} | {s.published_on} | {s.notes}")
    source_text = "\n".join(line for line in lines if line.strip())
    if not source_text.strip():
        return {"status": "unavailable", "reason": "Add notes or sources to this report first.", "code": "no_source"}
    return ai_service.run_action(db, ctx, "research.summary", SYSTEM, f"TEXT:\n{source_text[:6000]}", make_validator(source_text), provider=provider)
