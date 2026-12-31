"""Reports built from live records. Every number comes from a query; nothing is estimated.

A section the user cannot read is left out and listed under ``skipped``.
"""

import datetime as dt
from collections import Counter
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.core.work import OPEN_STATUSES, REQUEST_CLOSED
from app.dependencies import AuthContext
from app.models import EmailDraft
from app.services.calendar.service import list_occurrences
from app.services.documents.service import list_documents
from app.services.meetings.service import list_meetings
from app.services.research.service import list_reports
from app.services.stakeholders.service import list_requests, list_stakeholders
from app.services.tasks.service import list_tasks
from app.services.users.service import get_settings
from app.services.communications.service import require_drafter

REPORT_TYPES: dict[str, str] = {
    "task_overview": "Task overview",
    "overdue_tasks": "Overdue tasks",
    "meetings_actions": "Meetings and action items",
    "stakeholder_requests": "Stakeholder requests",
    "calendar_load": "Calendar load",
    "communications_activity": "Email and document activity",
    "research_sources": "Research and sources",
}
MAX_ROWS = 200
MAX_DAYS = 366
REQUEST_LABELS = {"open": "Open", "awaiting_response": "Awaiting response", "responded": "Responded", "closed": "Closed"}
TASK_LABELS = {"not_started": "Not started", "in_progress": "In progress", "waiting": "Waiting", "blocked": "Blocked", "completed": "Completed", "cancelled": "Cancelled"}


def _range(db: Session, ctx: AuthContext, date_from: Optional[str], date_to: Optional[str]) -> tuple[dt.date, dt.date, dt.datetime, dt.datetime, str]:
    tz = ZoneInfo(get_settings(db, ctx.user).timezone)
    today = utcnow().astimezone(tz).date()
    try:
        end_day = dt.date.fromisoformat(date_to) if date_to else today
        start_day = dt.date.fromisoformat(date_from) if date_from else end_day - dt.timedelta(days=29)
    except ValueError as exc:
        raise ValidationError("Use the date format YYYY-MM-DD.", details=[{"field": "date_from", "message": "Use YYYY-MM-DD."}]) from exc
    if end_day < start_day:
        raise ValidationError("The end date must be on or after the start date.", details=[{"field": "date_to", "message": "Must be after the start date."}])
    if (end_day - start_day).days > MAX_DAYS:
        raise ValidationError("Choose a period of one year or less.", details=[{"field": "date_to", "message": "Period too long."}])
    start_dt = dt.datetime.combine(start_day, dt.time.min, tzinfo=tz).astimezone(dt.timezone.utc)
    end_dt = dt.datetime.combine(end_day + dt.timedelta(days=1), dt.time.min, tzinfo=tz).astimezone(dt.timezone.utc)
    return start_day, end_day, start_dt, end_dt, tz.key


def _in(value: Optional[dt.datetime], start: dt.datetime, end: dt.datetime) -> bool:
    v = as_utc(value)
    return v is not None and start <= v < end


def _table(title: str, headers: list[str], rows: list[list[Any]]) -> dict[str, Any]:
    truncated = len(rows) > MAX_ROWS
    return {"title": title, "headers": headers, "rows": [[("" if c is None else c) for c in r] for r in rows[:MAX_ROWS]], "truncated": truncated}


def _counter_items(counter: Counter, labels: dict[str, str] | None = None) -> list[dict[str, Any]]:
    return [{"label": (labels or {}).get(k, k.replace("_", " ").capitalize()), "count": v} for k, v in counter.most_common()]


# --- the seven report types ---------------------------------------------------

def _task_overview(db, ctx, start, end, now, tz):
    tasks = list_tasks(db, ctx, str(tz), view="all", now=now)
    scoped = [t for t in tasks if _in(t.created_at, start, end)]
    by_status = Counter(t.status for t in scoped)
    by_priority = Counter(t.priority for t in scoped)
    open_count = sum(1 for t in scoped if t.status in OPEN_STATUSES)
    return {
        "cards": [{"label": "Tasks created", "value": len(scoped)}, {"label": "Still open", "value": open_count}, {"label": "Completed", "value": by_status.get("completed", 0)}],
        "tables": [_table("Tasks by status", ["Status", "Tasks"], [[TASK_LABELS.get(k, k), v] for k, v in by_status.most_common()])],
        "chart": {"title": "Tasks by priority", "items": _counter_items(by_priority)},
    }


def _overdue_tasks(db, ctx, start, end, now, tz):
    tasks = list_tasks(db, ctx, str(tz), view="overdue", now=now)
    rows = [[t.title, TASK_LABELS.get(t.status, t.status), t.priority, as_utc(t.due_at).date().isoformat() if t.due_at else ""] for t in tasks]
    return {
        "cards": [{"label": "Overdue tasks", "value": len(tasks)}],
        "tables": [_table("Overdue tasks", ["Task", "Status", "Priority", "Due"], rows)],
        "chart": None,
    }


def _meetings_actions(db, ctx, start, end, now, tz):
    meetings = [m for m in list_meetings(db, ctx, date_from=start, date_to=end)]
    actions = [a for m in meetings for a in m.action_items]
    by_status = Counter(a.status for a in actions)
    rows = [[m.title, as_utc(m.starts_at).date().isoformat() if m.starts_at else "", len(m.action_items), sum(1 for a in m.action_items if a.status == "approved")] for m in meetings]
    return {
        "cards": [{"label": "Meetings", "value": len(meetings)}, {"label": "Action items", "value": len(actions)}, {"label": "Approved as tasks", "value": by_status.get("approved", 0)}],
        "tables": [_table("Meetings", ["Meeting", "Date", "Action items", "Approved"], rows)],
        "chart": {"title": "Action items by status", "items": _counter_items(by_status)},
    }


def _stakeholder_requests(db, ctx, start, end, now, tz):
    reqs = [r for r in list_requests(db, ctx, status=None, stakeholder_id=None, mine=False) if _in(r.created_at, start, end)]
    by_status = Counter(r.status for r in reqs)
    overdue = [r for r in reqs if r.status not in REQUEST_CLOSED and r.due_at is not None and as_utc(r.due_at) < now]
    rows = [[r.title, REQUEST_LABELS.get(r.status, r.status), as_utc(r.due_at).date().isoformat() if r.due_at else ""] for r in overdue]
    return {
        "cards": [{"label": "Requests created", "value": len(reqs)}, {"label": "Open or awaiting", "value": sum(1 for r in reqs if r.status not in REQUEST_CLOSED)}, {"label": "Overdue", "value": len(overdue)}],
        "tables": [_table("Overdue requests", ["Request", "Status", "Due"], rows)],
        "chart": {"title": "Requests by status", "items": _counter_items(by_status, REQUEST_LABELS)},
    }


def _calendar_load(db, ctx, start, end, now, tz):
    if "calendar:read" not in ctx.permissions:
        raise PermissionDenied("No calendar access.")
    if (end - start).days > 100:
        raise ValidationError("The calendar report covers 100 days at most.", details=[{"field": "date_to", "message": "Choose 100 days or less for this report."}])
    occ = list_occurrences(db, start, end)
    per_day = Counter(o["occurrence_starts_local"][:10] for o in occ)
    days = sorted(per_day)
    busiest = max(per_day.items(), key=lambda kv: kv[1]) if per_day else None
    return {
        "cards": [{"label": "Events", "value": len(occ)}, {"label": "Days with events", "value": len(per_day)}, {"label": "Busiest day", "value": busiest[0] if busiest else "—"}],
        "tables": [_table("Events per day", ["Day", "Events"], [[d, per_day[d]] for d in days])],
        "chart": {"title": "Events per day", "items": [{"label": d, "count": per_day[d]} for d in days[:31]]},
    }


def _communications_activity(db, ctx, start, end, now, tz):
    require_drafter(ctx)
    drafts = [d for d in db.scalars(select(EmailDraft).where(EmailDraft.deleted_at.is_(None))).all() if _in(d.created_at, start, end)]
    docs = [d for d in list_documents(db, ctx, doc_type=None, q=None) if _in(d.created_at, start, end)]
    from app.core.work import DOCUMENT_TYPES
    doc_labels = {k: k.replace("_", " ").capitalize() for k in DOCUMENT_TYPES}
    by_kind = Counter(d.kind for d in drafts)
    by_doc = Counter(d.doc_type for d in docs)
    return {
        "cards": [{"label": "Email drafts", "value": len(drafts)}, {"label": "Approved, not sent", "value": sum(1 for d in drafts if d.status == "confirmed")}, {"label": "Documents created", "value": len(docs)}],
        "tables": [
            _table("Email drafts by type", ["Type", "Drafts"], [[k.replace("_", " ").capitalize(), v] for k, v in by_kind.most_common()]),
            _table("Documents by type", ["Type", "Documents"], [[doc_labels.get(k, k), v] for k, v in by_doc.most_common()]),
        ],
        "chart": {"title": "Documents by type", "items": _counter_items(by_doc, doc_labels)},
    }


def _research_sources(db, ctx, start, end, now, tz):
    reports = [r for r in list_reports(db, ctx, category=None, q=None) if _in(r.created_at, start, end)]
    sources = [s for r in reports for s in r.sources]
    by_check = Counter(s.verification for s in sources)
    labels = {"unverified": "Not checked", "link_opened": "Link opened", "checked": "Checked against the claim", "not_found": "Link broken or not found"}
    by_cat = Counter(r.category for r in reports)
    return {
        "cards": [{"label": "Reports", "value": len(reports)}, {"label": "Sources", "value": len(sources)}, {"label": "Checked", "value": by_check.get("checked", 0)}],
        "tables": [_table("Sources by check status", ["Status", "Sources"], [[labels.get(k, k), v] for k, v in by_check.most_common()])],
        "chart": {"title": "Reports by category", "items": _counter_items(by_cat)},
    }


BUILDERS: dict[str, Callable] = {
    "task_overview": _task_overview,
    "overdue_tasks": _overdue_tasks,
    "meetings_actions": _meetings_actions,
    "stakeholder_requests": _stakeholder_requests,
    "calendar_load": _calendar_load,
    "communications_activity": _communications_activity,
    "research_sources": _research_sources,
}


def build(db: Session, ctx: AuthContext, report_type: str, date_from: Optional[str], date_to: Optional[str]) -> dict[str, Any]:
    if "reports:read" not in ctx.permissions:
        raise PermissionDenied("You do not have permission to view reports.")
    if report_type not in REPORT_TYPES:
        raise ValidationError("Choose a listed report.", details=[{"field": "type", "message": "Choose a listed report."}])
    start_day, end_day, start, end, tz_name = _range(db, ctx, date_from, date_to)
    now = utcnow()
    try:
        body = BUILDERS[report_type](db, ctx, start, end, now, tz_name)
        skipped = False
    except PermissionDenied:
        body = {"cards": [], "tables": [], "chart": None}
        skipped = True
    return {
        "type": report_type,
        "title": REPORT_TYPES[report_type],
        "period": {"from": start_day.isoformat(), "to": end_day.isoformat(), "timezone": tz_name},
        "generated_at": now.isoformat(),
        "available": not skipped,
        "unavailable_reason": "Your role does not include the data for this report." if skipped else "",
        **body,
    }


def describe_types() -> list[dict[str, str]]:
    return [{"key": k, "label": v} for k, v in REPORT_TYPES.items()]


def markup(report: dict[str, Any]) -> str:
    """Report as light markup, for DOCX and PDF. Only numbers the report already holds."""
    lines = [f"# {report['title']}", f"Period: {report['period']['from']} to {report['period']['to']} ({report['period']['timezone']})", ""]
    if not report["available"]:
        lines += ["## Not available", f"- {report['unavailable_reason']}"]
        return "\n".join(lines)
    lines.append("## Summary")
    lines += [f"- {c['label']}: {c['value']}" for c in report["cards"]]
    for t in report["tables"]:
        lines.append("")
        lines.append(f"## {t['title']}")
        if not t["rows"]:
            lines.append("- No rows in this period.")
        for r in t["rows"]:
            lines.append("- " + " — ".join(str(c) for c in r))
        if t["truncated"]:
            lines.append(f"- Showing the first {MAX_ROWS} rows.")
    if report["chart"]:
        lines.append("")
        lines.append(f"## {report['chart']['title']}")
        lines += [f"- {i['label']}: {i['count']}" for i in report["chart"]["items"]] or ["- No data."]
    return "\n".join(lines)


def xlsx_bytes(report: dict[str, Any]) -> bytes:
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheet_rows(report):
        ws = wb.create_sheet(title=name or "Sheet")
        for r in rows:
            ws.append(r)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        ws.freeze_panes = "A2"
        ws.column_dimensions[ws.cell(row=1, column=1).column_letter].width = 28
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def sheet_rows(report: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    """Sheets for XLSX: a summary sheet, then one per table, plus the chart data."""
    sheets: list[tuple[str, list[list[Any]]]] = [("Summary", [["Measure", "Value"]] + [[c["label"], c["value"]] for c in report["cards"]])]
    for t in report["tables"]:
        sheets.append((t["title"][:31], [t["headers"]] + t["rows"]))
    if report["chart"]:
        sheets.append((report["chart"]["title"][:31], [["Label", "Count"]] + [[i["label"], i["count"]] for i in report["chart"]["items"]]))
    return sheets
