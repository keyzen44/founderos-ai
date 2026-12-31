"""DOCX and PDF output for documents, built from the same markup as the editor."""

import io
import re
from xml.sax.saxutils import escape

from app.services.documents.markup import blocks

FORMATS = {
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    "pdf": ("application/pdf", "pdf"),
}


def safe_name(title: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    return slug[:60] or "document"


def export_docx(title: str, content: str) -> bytes:
    from docx import Document

    doc = Document()
    doc.add_heading(title, level=0)
    for kind, text in blocks(content):
        if kind == "heading1":
            doc.add_heading(text, level=1)
        elif kind == "heading2":
            doc.add_heading(text, level=2)
        elif kind == "bullet":
            doc.add_paragraph(text, style="List Bullet")
        else:
            doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_pdf(title: str, content: str) -> bytes:
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    story: list = [Paragraph(escape(title), styles["Title"])]
    for kind, text in blocks(content):
        safe = escape(text)
        if kind == "heading1":
            story += [Spacer(1, 8), Paragraph(safe, styles["Heading1"])]
        elif kind == "heading2":
            story += [Spacer(1, 6), Paragraph(safe, styles["Heading2"])]
        elif kind == "bullet":
            story.append(Paragraph(f"&bull; {safe}", styles["BodyText"]))
        else:
            story.append(Paragraph(safe, styles["BodyText"]))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, title=title, pagesize=(612, 792)).build(story)
    return buf.getvalue()
