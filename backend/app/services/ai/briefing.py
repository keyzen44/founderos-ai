"""Founder briefing. Facts come from the permission-checked dashboard data and are always shown.
The model may add a short narrative, but it may not introduce any figure that is not in the facts.
"""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.dependencies import AuthContext
from app.services.ai import service as ai_service
from app.services.ai.provider import Provider
from app.services.dashboard.service import build_dashboard

SYSTEM = (
    "You write a short morning briefing for a founder. Use only the facts provided. "
    "Do not add any number, date, name or claim that is not in the facts. Two to three sentences, plain English. "
    'Reply with JSON only: {"text": string}.'
)
NUMBER_RE = re.compile(r"\d+(?:[.:/-]\d+)*")


def facts_from(dashboard: dict[str, Any], permissions: frozenset[str]) -> list[str]:
    counts = dashboard.get("counts", {})
    out: list[str] = []
    if "calendar:read" in permissions:
        meetings = dashboard.get("today_meetings", [])
        if not meetings:
            out.append("No meetings today.")
        else:
            out.append(f"{len(meetings)} meeting(s) today.")
            for m in meetings[:5]:
                title = str(m.get("title", "Meeting"))
                when = str(m.get("starts_local") or "").strip()
                out.append(f"{title} at {when}" if when else title)
    if counts:
        out.append(f"{counts.get('open_tasks', 0)} open task(s), {counts.get('overdue_tasks', 0)} overdue, "
                   f"{counts.get('due_today', 0)} due today, {counts.get('blocked_tasks', 0)} blocked.")
    for conflict in dashboard.get("conflicts_today", [])[:3]:
        out.append(f"Overlap today: {conflict.get('first', '')} and {conflict.get('second', '')}.")
    for item in dashboard.get("attention", [])[:5]:
        out.append(str(item.get("message", "")))
    return [f for f in out if f]


def _numbers(text: str) -> set[str]:
    return set(NUMBER_RE.findall(text))


def make_validator(fact_text: str):
    allowed = _numbers(fact_text)

    def validate(raw: dict[str, Any]) -> str:
        text = raw.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("no text")
        text = text.strip()[:800]
        extra = _numbers(text) - allowed
        if extra:
            raise ValueError("new figures: " + ", ".join(sorted(extra)[:5]))
        return text

    return validate


def briefing(db: Session, ctx: AuthContext, tz: str, provider: Provider | None = None) -> dict[str, Any]:
    dashboard = build_dashboard(db, ctx, tz)
    facts = facts_from(dashboard, ctx.permissions)
    if not facts:
        return {"status": "facts_only", "facts": [], "narrative": None, "reason": "Nothing scheduled or open to report yet."}
    fact_text = "\n".join(facts)
    result = ai_service.run_action(db, ctx, "dashboard.briefing", SYSTEM, f"FACTS:\n{fact_text}", make_validator(fact_text), provider=provider)
    if result["status"] == "completed":
        return {"status": "completed", "facts": facts, "narrative": result["data"], "reason": ""}
    return {"status": "facts_only", "facts": facts, "narrative": None, "reason": result["reason"]}
