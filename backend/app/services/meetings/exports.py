"""Export a meeting record to DOCX, PDF or XLSX.

Exports contain the full record (notes, summary, actions, attendees). Only
callers with ``meetings:manage`` may export, which the route enforces.
"""

import io
import re
from typing import Any

from app.services.meetings.service import serialize_meeting

FORMATS = {
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    "pdf": ("application/pdf", "pdf"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
}


def _safe_name(title: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    return slug[:60] or "meeting"


def _when(data: dict[str, Any]) -> str:
    if not data.get("starts_local"):
        return "Not scheduled"
    return f"{data['starts_local'].replace('T', ' ')} ({data['timezone']})"


def _blocks(data: dict[str, Any]) -> list[tuple[str, Any]]:
    """Shared content order for DOCX and PDF."""
    attendees = ", ".join(data["attendees"]) or "None recorded"
    actions = [
        f"{a['title']} — owner: {a['owner']['full_name'] if a['owner'] else 'unassigned'}, "
        f"due: {a['due_local'] or 'no date'}, status: {a['status']}"
        for a in data["action_items"]
    ]
    return [
        ("heading", data["title"]),
        ("para", f"When: {_when(data)}"),
        ("para", f"Location: {data['location'] or 'Not recorded'}"),
        ("para", f"Attendees: {attendees}"),
        ("subheading", "Agenda"),
        ("para", data["agenda"] or "No agenda recorded."),
        ("subheading", "Notes"),
        ("para", data["notes"] or "No notes recorded."),
        ("subheading", "Summary"),
        ("para", data["summary"] or "No summary recorded."),
        ("subheading", "Action items"),
        *([("bullet", a) for a in actions] or [("para", "No action items.")]),
    ]


def export_docx(data: dict[str, Any]) -> bytes:
    from docx import Document

    doc = Document()
    for kind, value in _blocks(data):
        if kind == "heading":
            doc.add_heading(value, level=0)
        elif kind == "subheading":
            doc.add_heading(value, level=2)
        elif kind == "bullet":
            doc.add_paragraph(value, style="List Bullet")
        else:
            doc.add_paragraph(value)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_pdf(data: dict[str, Any]) -> bytes:
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    styles = getSampleStyleSheet()
    story: list = []
    for kind, value in _blocks(data):
        text = escape(str(value))
        if kind == "heading":
            story.append(Paragraph(text, styles["Title"]))
        elif kind == "subheading":
            story.append(Spacer(1, 10))
            story.append(Paragraph(text, styles["Heading3"]))
        elif kind == "bullet":
            story.append(Paragraph(f"&bull; {text}", styles["BodyText"]))
        else:
            story.append(Paragraph(text.replace("\n", "<br/>"), styles["BodyText"]))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, title=data["title"], pagesize=(612, 792)).build(story)
    return buf.getvalue()


def export_xlsx(data: dict[str, Any]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    wb = Workbook()
    overview = wb.active
    overview.title = "Overview"
    rows = [
        ("Title", data["title"]),
        ("Status", data["status"]),
        ("When", _when(data)),
        ("Location", data["location"]),
        ("Attendees", ", ".join(data["attendees"])),
        ("Agenda", data["agenda"]),
        ("Notes", data["notes"]),
        ("Summary", data["summary"]),
    ]
    for label, value in rows:
        overview.append([label, value])
    for cell in overview["A"]:
        cell.font = Font(bold=True)
    for row in overview.iter_rows(min_row=1, max_row=len(rows), min_col=2, max_col=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    overview.column_dimensions["A"].width = 16
    overview.column_dimensions["B"].width = 90

    actions = wb.create_sheet("Action items")
    actions.append(["Action", "Owner", "Due", "Priority", "Status"])
    for cell in actions[1]:
        cell.font = Font(bold=True)
    for a in data["action_items"]:
        actions.append([a["title"], a["owner"]["full_name"] if a["owner"] else "", a["due_local"] or "", a["priority"], a["status"]])
    for col, width in zip("ABCDE", (60, 24, 18, 12, 14)):
        actions.column_dimensions[col].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_meeting(meeting, ctx, tz: str, fmt: str) -> tuple[bytes, str, str]:
    """Return (content, media_type, filename) for the requested format."""
    media, ext = FORMATS[fmt]
    data = serialize_meeting(meeting, ctx, tz)
    builders = {"docx": export_docx, "pdf": export_pdf, "xlsx": export_xlsx}
    return builders[fmt](data), media, f"{_safe_name(meeting.title)}.{ext}"
