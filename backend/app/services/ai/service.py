"""AI status and action logging. Logs record the action key and outcome only, never the text."""

from typing import Any

from sqlalchemy.orm import Session

from app.dependencies import AuthContext
from app.models.ai import AIActionLog
from app.services.ai.provider import AIUnavailable, Provider, get_provider, run_structured

SETUP_STEPS = [
    "Install Ollama from https://ollama.com on the machine that runs this server.",
    "Start it, then pull the model named in OLLAMA_MODEL, for example: ollama pull llama3.1",
    "Set OLLAMA_BASE_URL if Ollama runs somewhere other than http://localhost:11434.",
    "Restart the FounderOS AI server. This page should then show Connected.",
    "Without Ollama, the rest of the app keeps working. AI-only features show as unavailable.",
]


def status(db: Session | None = None, provider: Provider | None = None) -> dict[str, Any]:
    active = provider or get_provider(db)
    info = active.check()
    return {**info, "setup_steps": SETUP_STEPS, "features_depending_on_ai": [
        "Meeting summaries and action extraction",
        "Email wording tools",
        "Founder briefing",
        "Live research",
    ]}


def record(db: Session, ctx: AuthContext | None, action: str, provider: str, outcome: str, reason: str = "") -> None:
    db.add(AIActionLog(user_id=ctx.user.id if ctx else None, action=action, provider=provider, status=outcome, reason=reason[:200]))
    db.commit()


def run_action(db: Session, ctx: AuthContext, action: str, system: str, user: str, validate, provider: Provider | None = None) -> dict[str, Any]:
    """Run one structured AI action. Returns {status, data} or {status, reason}; never raises for model failures."""
    active = provider or get_provider(db)
    try:
        data = run_structured(active, system, user, validate)
    except AIUnavailable as exc:
        record(db, ctx, action, active.name, exc.code, exc.reason)
        return {"status": "unavailable", "reason": exc.reason, "code": exc.code}
    record(db, ctx, action, active.name, "completed")
    return {"status": "completed", "data": data}
