"""Research assistant: categorised reports with user-entered sources and an honest run status.

Rules:
- Sources come only from the user. The app never invents a citation.
- Links are stored as entered; they are not fetched. Verification is recorded by the user.
- Live research needs a configured provider. Without one, a run is recorded as "unavailable" with the reason.
"""

import re
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.core.time import utcnow
from app.core.work import RESEARCH_CATEGORIES, RESEARCH_DEPTHS, RESEARCH_FORMATS, SOURCE_VERIFICATION
from app.dependencies import AuthContext
from app.models.research import ResearchReport, ResearchRun, ResearchSource

MANAGE = "research:manage"
MAX_SOURCES = 50
CATEGORY_LABELS = {
    "market": "Market", "competitor": "Competitor", "customer": "Customer", "regulatory": "Regulatory",
    "technology": "Technology", "funding": "Funding", "general": "General",
}
UNAVAILABLE_REASON = (
    "Live research is not configured on this server, so no sources were searched. "
    "You can write the report and add sources yourself; every source needs its link checked by you."
)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def require_manage(ctx: AuthContext) -> None:
    if MANAGE not in ctx.permissions:
        raise PermissionDenied("You do not have permission to use the research assistant.")


def get_report(db: Session, ctx: AuthContext, report_id: int) -> ResearchReport:
    require_manage(ctx)
    report = db.scalar(select(ResearchReport).where(ResearchReport.id == report_id, ResearchReport.deleted_at.is_(None)))
    if report is None:
        raise NotFoundError("Report not found.")
    return report


def list_reports(db: Session, ctx: AuthContext, *, category: Optional[str], q: Optional[str]) -> list[ResearchReport]:
    require_manage(ctx)
    stmt = select(ResearchReport).where(ResearchReport.deleted_at.is_(None))
    if category:
        stmt = stmt.where(ResearchReport.category == category)
    if q:
        stmt = stmt.where(ResearchReport.title.ilike(f"%{q.replace('%', '').replace('_', '')}%"))
    return list(db.scalars(stmt.order_by(ResearchReport.updated_at.desc(), ResearchReport.id.desc())))


def _check_choice(value: str, allowed: tuple[str, ...], field: str, label: str) -> str:
    if value not in allowed:
        raise ValidationError(f"Choose a listed {label}.", details=[{"field": field, "message": f"Choose a listed {label}."}])
    return value


def create_report(db: Session, ctx: AuthContext, data: dict[str, Any]) -> ResearchReport:
    require_manage(ctx)
    category = _check_choice(data.get("category", "general"), RESEARCH_CATEGORIES, "category", "category")
    depth = _check_choice(data.get("depth", "standard"), RESEARCH_DEPTHS, "depth", "depth")
    fmt = _check_choice(data.get("report_format", "report"), RESEARCH_FORMATS, "report_format", "format")
    query = (data.get("query") or "").strip()
    title = (data.get("title") or "").strip() or (query[:200] if query else f"{CATEGORY_LABELS[category]} research")
    count = int(data.get("source_count", 5))
    if not 1 <= count <= MAX_SOURCES:
        raise ValidationError(f"Ask for between 1 and {MAX_SOURCES} sources.", details=[{"field": "source_count", "message": "Out of range."}])
    report = ResearchReport(
        title=title[:200], category=category, query=query[:500], depth=depth, source_count=count,
        report_format=fmt, body="", created_by=ctx.user.id,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def update_report(db: Session, ctx: AuthContext, report: ResearchReport, data: dict[str, Any]) -> ResearchReport:
    require_manage(ctx)
    if "title" in data and data["title"] is not None:
        title = data["title"].strip()
        if not title:
            raise ValidationError("Give the report a title.", details=[{"field": "title", "message": "Required."}])
        report.title = title[:200]
    if "body" in data and data["body"] is not None:
        report.body = data["body"][:50000]
    if "category" in data and data["category"] is not None:
        report.category = _check_choice(data["category"], RESEARCH_CATEGORIES, "category", "category")
    db.commit()
    db.refresh(report)
    return report


def delete_report(db: Session, ctx: AuthContext, report: ResearchReport) -> None:
    require_manage(ctx)
    report.deleted_at = utcnow()
    db.commit()


def _check_url(url: str) -> str:
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or len(url) > 2000:
        raise ValidationError("Enter a full web link starting with http:// or https://.", details=[{"field": "url", "message": "Enter a full web link."}])
    return url


def add_source(db: Session, ctx: AuthContext, report: ResearchReport, data: dict[str, Any]) -> ResearchSource:
    require_manage(ctx)
    if len(report.sources) >= MAX_SOURCES:
        raise ValidationError(f"A report holds at most {MAX_SOURCES} sources.", details=[{"field": "url", "message": "Source limit reached."}])
    published = (data.get("published_on") or "").strip()
    if published and not DATE.match(published):
        raise ValidationError("Use the date format YYYY-MM-DD.", details=[{"field": "published_on", "message": "Use YYYY-MM-DD."}])
    source = ResearchSource(
        report_id=report.id,
        position=max((s.position for s in report.sources), default=-1) + 1,
        title=(data.get("title") or "").strip()[:200] or "Untitled source",
        url=_check_url(data.get("url", "")),
        publisher=(data.get("publisher") or "").strip()[:120],
        published_on=published,
        verification="unverified",
        notes=(data.get("notes") or "").strip()[:500],
    )
    db.add(source)
    db.commit()
    db.expire_all()
    return source


def _source(report: ResearchReport, source_id: int) -> ResearchSource:
    src = next((s for s in report.sources if s.id == source_id), None)
    if src is None:
        raise NotFoundError("Source not found.")
    return src


def update_source(db: Session, ctx: AuthContext, report: ResearchReport, source_id: int, data: dict[str, Any]) -> ResearchSource:
    require_manage(ctx)
    src = _source(report, source_id)
    if "verification" in data and data["verification"] is not None:
        src.verification = _check_choice(data["verification"], SOURCE_VERIFICATION, "verification", "verification status")
    if "url" in data and data["url"] is not None:
        src.url = _check_url(data["url"])
    if "title" in data and data["title"] is not None:
        src.title = data["title"].strip()[:200] or src.title
    if "notes" in data and data["notes"] is not None:
        src.notes = data["notes"].strip()[:500]
    db.commit()
    db.expire_all()
    return src


def delete_source(db: Session, ctx: AuthContext, report: ResearchReport, source_id: int) -> None:
    require_manage(ctx)
    db.delete(_source(report, source_id))
    db.commit()
    db.expire_all()


def provider_state() -> tuple[str, str]:
    """Return (state, reason). State is "unavailable" until a provider adapter exists and is keyed."""
    provider = settings.research_provider
    if provider in ("", "none"):
        return "unavailable", UNAVAILABLE_REASON
    key = settings.tavily_api_key if provider == "tavily" else settings.serper_api_key
    if not key:
        return "unavailable", f"The {provider} provider is selected, but its API key is not set. No search was run."
    # The adapter for live search is not built yet. Never pretend that a search ran.
    return "unavailable", (
        f"The {provider} provider has a key, but live search is not built yet. No search was run."
    )


def run_research(db: Session, ctx: AuthContext, report: ResearchReport) -> ResearchRun:
    """Attempt a live search. Until one is available, record the honest status and search nothing."""
    require_manage(ctx)
    status, reason = provider_state()
    run = ResearchRun(report_id=report.id, query=report.query, status=status, reason=reason, created_by=ctx.user.id)
    db.add(run)
    db.commit()
    db.expire_all()
    return run


def source_list_markup(report: ResearchReport) -> str:
    lines = []
    for s in report.sources:
        meta = " · ".join(x for x in [s.publisher, s.published_on, SOURCE_LABELS.get(s.verification, "")] if x)
        lines.append(f"- {s.title} — {meta} — {s.url}" if meta else f"- {s.title} — {s.url}")
    return "\n".join(lines)


SOURCE_LABELS = {
    "unverified": "Not checked",
    "link_opened": "Link opened",
    "checked": "Checked against the claim",
    "not_found": "Link broken or not found",
}


def export_content(report: ResearchReport) -> str:
    """Body plus a Sources section, built only from what the user entered."""
    parts = [report.body.strip()] if report.body.strip() else []
    if report.sources:
        parts.append("## Sources\n" + source_list_markup(report))
    else:
        parts.append("## Sources\n- No sources have been added yet.")
    return "\n\n".join(parts)


def serialize_report(report: ResearchReport) -> dict[str, Any]:
    return {
        "id": report.id,
        "title": report.title,
        "category": report.category,
        "category_label": CATEGORY_LABELS.get(report.category, report.category),
        "query": report.query,
        "depth": report.depth,
        "source_count": report.source_count,
        "report_format": report.report_format,
        "body": report.body,
        "author": {"id": report.author.id, "full_name": report.author.full_name} if report.author else None,
        "updated_at": report.updated_at.isoformat() if report.updated_at else None,
        "sources": [
            {
                "id": s.id, "title": s.title, "url": s.url, "publisher": s.publisher, "published_on": s.published_on,
                "verification": s.verification, "verification_label": SOURCE_LABELS.get(s.verification, s.verification), "notes": s.notes,
            }
            for s in report.sources
        ],
        "verified_count": sum(1 for s in report.sources if s.verification == "checked"),
        "runs": [
            {"id": r.id, "query": r.query, "status": r.status, "reason": r.reason, "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in report.runs[:20]
        ],
        "live_research": provider_state()[0],
    }
