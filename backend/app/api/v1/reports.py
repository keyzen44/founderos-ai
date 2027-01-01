"""Reports: seven types built from live data, with XLSX, DOCX and PDF export."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.documents.exports import export_docx, export_pdf, safe_name
from app.services.reports import service as svc

router = APIRouter(prefix="/reports", tags=["reports"])
FORMATS = {
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    "pdf": ("application/pdf", "pdf"),
}


@router.get("/types")
def types(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"data": {"types": svc.describe_types()}}


@router.get("/{report_type}")
def run(
    report_type: str,
    date_from: Optional[str] = Query(None, max_length=10),
    date_to: Optional[str] = Query(None, max_length=10),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    return {"data": {"report": svc.build(db, ctx, report_type, date_from, date_to)}}


@router.get("/{report_type}/export")
def export(
    report_type: str,
    format: str = Query(..., max_length=8),
    date_from: Optional[str] = Query(None, max_length=10),
    date_to: Optional[str] = Query(None, max_length=10),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> Response:
    if format not in FORMATS:
        raise ValidationError("Choose xlsx, docx or pdf.", details=[{"field": "format", "message": "Choose xlsx, docx or pdf."}])
    report = svc.build(db, ctx, report_type, date_from, date_to)
    if format == "xlsx":
        content = svc.xlsx_bytes(report)
    elif format == "docx":
        content = export_docx(report["title"], svc.markup(report))
    else:
        content = export_pdf(report["title"], svc.markup(report))
    media, ext = FORMATS[format]
    name = f"{safe_name(report['title'])} {report['period']['from']} to {report['period']['to']}"
    return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{safe_name(name)}.{ext}"', "Cache-Control": "no-store"})
