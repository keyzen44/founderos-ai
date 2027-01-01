"""Research assistant: reports, sources, honest run status, and export."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.work import RESEARCH_CATEGORIES, RESEARCH_DEPTHS, RESEARCH_FORMATS, SOURCE_VERIFICATION
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.research import ResearchIn, ResearchPatch, SourceIn, SourcePatch
from app.services.documents.exports import FORMATS, export_docx, export_pdf, safe_name
from app.services.research import service as svc

router = APIRouter(prefix="/research", tags=["research"])


@router.get("/catalogue")
def catalogue(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    svc.require_manage(ctx)
    return {
        "data": {
            "categories": [{"key": c, "label": svc.CATEGORY_LABELS[c]} for c in RESEARCH_CATEGORIES],
            "depths": list(RESEARCH_DEPTHS),
            "formats": list(RESEARCH_FORMATS),
            "verification": [{"key": v, "label": svc.SOURCE_LABELS[v]} for v in SOURCE_VERIFICATION],
        }
    }


@router.get("")
def list_all(
    category: Optional[str] = Query(None, max_length=24),
    q: Optional[str] = Query(None, max_length=120),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    if category is not None and category not in RESEARCH_CATEGORIES:
        raise ValidationError("Unknown category.", details=[{"field": "category", "message": "Choose a listed category."}])
    reports = svc.list_reports(db, ctx, category=category, q=q)
    return {"data": {"items": [{"id": r.id, "title": r.title, "category_label": svc.CATEGORY_LABELS[r.category], "updated_at": r.updated_at.isoformat(), "source_count": len(r.sources)} for r in reports]}}


@router.post("", status_code=201)
def create(payload: ResearchIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    report = svc.create_report(db, ctx, payload.model_dump())
    return {"data": {"report": svc.serialize_report(report)}}


@router.get("/{report_id}")
def get_one(report_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"report": svc.serialize_report(svc.get_report(db, ctx, report_id))}}


@router.patch("/{report_id}")
def update(report_id: int, payload: ResearchPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    report = svc.get_report(db, ctx, report_id)
    report = svc.update_report(db, ctx, report, payload.model_dump(exclude_unset=True))
    return {"data": {"report": svc.serialize_report(report)}}


@router.delete("/{report_id}")
def delete(report_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    svc.delete_report(db, ctx, svc.get_report(db, ctx, report_id))
    return {"data": {"status": "deleted"}}


@router.post("/{report_id}/sources", status_code=201)
def add_source(report_id: int, payload: SourceIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    report = svc.get_report(db, ctx, report_id)
    svc.add_source(db, ctx, report, payload.model_dump())
    return {"data": {"report": svc.serialize_report(svc.get_report(db, ctx, report_id))}}


@router.patch("/{report_id}/sources/{source_id}")
def update_source(report_id: int, source_id: int, payload: SourcePatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    report = svc.get_report(db, ctx, report_id)
    svc.update_source(db, ctx, report, source_id, payload.model_dump(exclude_unset=True))
    return {"data": {"report": svc.serialize_report(svc.get_report(db, ctx, report_id))}}


@router.delete("/{report_id}/sources/{source_id}")
def delete_source(report_id: int, source_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    report = svc.get_report(db, ctx, report_id)
    svc.delete_source(db, ctx, report, source_id)
    return {"data": {"report": svc.serialize_report(svc.get_report(db, ctx, report_id))}}


@router.post("/{report_id}/run")
def run(report_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    report = svc.get_report(db, ctx, report_id)
    run_row = svc.run_research(db, ctx, report)
    return {"data": {"run": {"id": run_row.id, "status": run_row.status, "reason": run_row.reason}, "report": svc.serialize_report(svc.get_report(db, ctx, report_id))}}


@router.get("/{report_id}/export")
def export(report_id: int, format: str = Query(..., max_length=8), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    if format not in FORMATS:
        raise ValidationError("Choose docx or pdf.", details=[{"field": "format", "message": "Choose docx or pdf."}])
    report = svc.get_report(db, ctx, report_id)
    content = svc.export_content(report)
    data = export_docx(report.title, content) if format == "docx" else export_pdf(report.title, content)
    media, ext = FORMATS[format]
    return Response(
        content=data,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{safe_name(report.title)}.{ext}"', "Cache-Control": "no-store"},
    )
