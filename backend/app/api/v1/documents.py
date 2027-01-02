"""Document studio endpoints: documents, versions, uploads and exports."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.documents import DocumentAssistIn, DocumentIn, DocumentPatch
from app.services.ai.document_assist import ACTIONS as ASSIST_ACTIONS, run_document_assist
from app.services.documents import service as svc
from app.services.documents.exports import FORMATS, export_docx, export_pdf, safe_name
from app.services.documents.templates import TYPE_LABELS, FIELD_LABELS, type_catalogue
from app.services.users.service import get_settings

router = APIRouter(prefix="/documents", tags=["documents"])


def _tz(db: Session, ctx: AuthContext) -> str:
    return get_settings(db, ctx.user).timezone


@router.get("/catalogue")
def catalogue(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"data": {"types": type_catalogue(), "field_labels": FIELD_LABELS, "labels": TYPE_LABELS}}


@router.get("")
def list_all(
    doc_type: Optional[str] = Query(None, max_length=24),
    q: Optional[str] = Query(None, max_length=120),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    if doc_type is not None and doc_type not in TYPE_LABELS:
        raise ValidationError("Unknown document type.", details=[{"field": "doc_type", "message": "Choose a listed type."}])
    docs = svc.list_documents(db, ctx, doc_type=doc_type, q=q)
    return {"data": {"items": [svc.serialize(d, full=False) for d in docs]}}


@router.post("", status_code=201)
def create(payload: DocumentIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    return {"data": {"document": svc.serialize(svc.create_document(db, ctx, payload, tz))}}


@router.post("/upload", status_code=201)
def upload(
    file: UploadFile = File(...),
    visibility: str = Query("private", pattern="^(private|team)$"),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    svc.require_manage(ctx)
    data = file.file.read(svc.MAX_UPLOAD_BYTES + 1)
    doc = svc.upload_document(db, ctx, file.filename or "", data, visibility)
    return {"data": {"document": svc.serialize(doc)}}


@router.get("/{doc_id}")
def get_one(doc_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"document": svc.serialize(svc.get_document(db, ctx, doc_id))}}


@router.patch("/{doc_id}")
def update(doc_id: int, payload: DocumentPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    doc = svc.get_document(db, ctx, doc_id)
    return {"data": {"document": svc.serialize(svc.update_document(db, ctx, doc, payload))}}


@router.delete("/{doc_id}")
def delete(doc_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    doc = svc.get_document(db, ctx, doc_id)
    svc.delete_document(db, ctx, doc)
    return {"data": {"status": "deleted"}}


@router.post("/{doc_id}/restore/{version_no}")
def restore(doc_id: int, version_no: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    doc = svc.get_document(db, ctx, doc_id)
    return {"data": {"document": svc.serialize(svc.restore_version(db, ctx, doc, version_no))}}


@router.post("/{doc_id}/ai/{action}")
def ai_assist(doc_id: int, action: str, payload: DocumentAssistIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Suggestion from the model. Nothing is saved; the user applies it in the editor and saves."""
    if action not in ASSIST_ACTIONS:
        raise ValidationError("Unknown action.", details=[{"field": "action", "message": "Choose a listed action."}])
    svc.require_manage(ctx)
    doc = svc.get_document(db, ctx, doc_id)
    return {"data": run_document_assist(db, ctx, doc, action, payload.instruction)}


@router.get("/{doc_id}/export")
def export(doc_id: int, format: str = Query(..., max_length=8), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    if format not in FORMATS:
        raise ValidationError("Choose docx or pdf.", details=[{"field": "format", "message": "Choose docx or pdf."}])
    doc = svc.get_document(db, ctx, doc_id)
    content = export_docx(doc.title, doc.content) if format == "docx" else export_pdf(doc.title, doc.content)
    media, ext = FORMATS[format]
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{safe_name(doc.title)}.{ext}"', "Cache-Control": "no-store"},
    )


@router.get("/{doc_id}/original")
def original(doc_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    doc = svc.get_document(db, ctx, doc_id)
    data, filename = svc.original_file(db, ctx, doc)
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "X-Content-SHA256": doc.original_sha256, "Cache-Control": "no-store"},
    )
