"""Document studio: documents, versions, uploads with preserved originals, exports."""

import datetime as dt
import hashlib
import io
from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.dependencies import AuthContext
from app.models import Document, DocumentVersion
from app.schemas.documents import DocumentIn, DocumentPatch
from app.services.calendar.timeutil import zone
from app.services.documents.markup import to_markup_from_docx
from app.services.documents.templates import render_template

READ = "documents:read"
MANAGE = "documents:manage"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_EXTENSIONS = (".docx", ".txt")


def _scope(ctx: AuthContext) -> list:
    base = [Document.deleted_at.is_(None)]
    if MANAGE in ctx.permissions:
        return base
    if READ in ctx.permissions:
        return base + [Document.visibility == "team"]
    raise PermissionDenied("You do not have permission to view documents.")


def require_manage(ctx: AuthContext) -> None:
    if MANAGE not in ctx.permissions:
        raise PermissionDenied("You do not have permission to change documents.")


def get_document(db: Session, ctx: AuthContext, doc_id: int) -> Document:
    doc = db.scalar(select(Document).where(Document.id == doc_id, *_scope(ctx)))
    if doc is None:
        raise NotFoundError("Document not found.")
    return doc


def list_documents(db: Session, ctx: AuthContext, *, doc_type: Optional[str], q: Optional[str]) -> list[Document]:
    stmt = select(Document).where(*_scope(ctx))
    if doc_type:
        stmt = stmt.where(Document.doc_type == doc_type)
    if q:
        needle = f"%{q.replace('%', '').replace('_', '')}%"
        stmt = stmt.where(or_(Document.title.ilike(needle), Document.content.ilike(needle)) if MANAGE in ctx.permissions else Document.title.ilike(needle))
    return list(db.scalars(stmt.order_by(Document.updated_at.desc(), Document.id.desc())))


def _snapshot(db: Session, doc: Document, ctx: AuthContext, note: str) -> None:
    db.add(
        DocumentVersion(
            document_id=doc.id,
            version_no=len(doc.versions) + 1,
            title=doc.title,
            content=doc.content,
            note=note[:200],
            created_by=ctx.user.id,
        )
    )


def serialize(doc: Document, *, full: bool = True) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": doc.id,
        "title": doc.title,
        "doc_type": doc.doc_type,
        "visibility": doc.visibility,
        "author": {"id": doc.author.id, "full_name": doc.author.full_name} if doc.author else None,
        "has_original": doc.original_bytes is not None,
        "original_filename": doc.original_filename,
        "original_sha256": doc.original_sha256,
        "updated_at": as_utc(doc.updated_at).isoformat() if doc.updated_at else None,
        "released_at": as_utc(doc.released_at).isoformat() if doc.released_at else None,
    }
    if full:
        data["content"] = doc.content
        data["versions"] = [
            {"version_no": v.version_no, "title": v.title, "note": v.note, "created_at": as_utc(v.created_at).isoformat() if v.created_at else None}
            for v in doc.versions
        ]
    return data


def create_document(db: Session, ctx: AuthContext, data: DocumentIn, tz: str) -> Document:
    require_manage(ctx)
    content = data.content
    if data.use_template:
        fields = dict(data.fields)
        fields.setdefault("author", ctx.user.full_name)
        fields.setdefault("date", dt.datetime.now(zone(tz)).date().isoformat())
        fields["title"] = data.title
        content = render_template(data.doc_type, fields)
    doc = Document(
        title=data.title,
        doc_type=data.doc_type,
        visibility=data.visibility,
        content=content,
        created_by=ctx.user.id,
    )
    db.add(doc)
    db.flush()
    _snapshot(db, doc, ctx, "Created")
    db.commit()
    db.refresh(doc)
    return doc


def update_document(db: Session, ctx: AuthContext, doc: Document, patch: DocumentPatch) -> Document:
    require_manage(ctx)
    fields = patch.model_dump(exclude_unset=True)
    note = fields.pop("note", "") or ""
    text_changed = False
    if "title" in fields and fields["title"] is not None and fields["title"] != doc.title:
        doc.title = fields["title"].strip()
        text_changed = True
    if "content" in fields and fields["content"] is not None and fields["content"] != doc.content:
        doc.content = fields["content"]
        text_changed = True
    if "visibility" in fields and fields["visibility"] is not None:
        doc.visibility = fields["visibility"]
    if text_changed:
        _snapshot(db, doc, ctx, note or "Edited")
    db.commit()
    db.refresh(doc)
    return doc


def restore_version(db: Session, ctx: AuthContext, doc: Document, version_no: int) -> Document:
    require_manage(ctx)
    target = next((v for v in doc.versions if v.version_no == version_no), None)
    if target is None:
        raise NotFoundError("That version does not exist.")
    doc.title, doc.content = target.title, target.content
    _snapshot(db, doc, ctx, f"Restored from version {version_no}")
    db.commit()
    db.refresh(doc)
    return doc


def delete_document(db: Session, ctx: AuthContext, doc: Document) -> None:
    require_manage(ctx)
    doc.deleted_at = utcnow()
    db.commit()


def upload_document(db: Session, ctx: AuthContext, filename: str, data: bytes, visibility: str) -> Document:
    """Store the upload exactly as received and create an editable copy from it."""
    require_manage(ctx)
    name = (filename or "").strip()
    lower = name.lower()
    if not lower.endswith(UPLOAD_EXTENSIONS):
        raise ValidationError("Upload a .docx or .txt file.", details=[{"field": "file", "message": "Unsupported file type."}])
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError("The file is larger than 10 MB.", code="FILE_TOO_LARGE", status_code=413)
    if not data:
        raise ValidationError("The file is empty.", details=[{"field": "file", "message": "Empty file."}])
    if lower.endswith(".txt"):
        content = data.decode("utf-8-sig", errors="replace")
    else:
        from docx import Document as DocxDocument

        try:
            content = to_markup_from_docx(DocxDocument(io.BytesIO(data)))
        except Exception as exc:  # noqa: BLE001
            raise ValidationError("Could not read this Word file.", details=[{"field": "file", "message": "Not a valid .docx file."}]) from exc
    content = content.replace("\x00", "")
    title = name.rsplit(".", 1)[0][:200] or "Untitled"
    doc = Document(
        title=title,
        doc_type="memo",
        visibility=visibility,
        content=content,
        original_filename=name[:255],
        original_sha256=hashlib.sha256(data).hexdigest(),
        original_bytes=data,
        created_by=ctx.user.id,
    )
    db.add(doc)
    db.flush()
    _snapshot(db, doc, ctx, f"Uploaded {name[:120]}")
    db.commit()
    db.refresh(doc)
    return doc


def original_file(db: Session, ctx: AuthContext, doc: Document) -> tuple[bytes, str]:
    if doc.original_bytes is None:
        raise NotFoundError("This document has no uploaded original.")
    if hashlib.sha256(doc.original_bytes).hexdigest() != doc.original_sha256:
        raise AppError("The stored original failed its checksum.", code="INTEGRITY_ERROR", status_code=500)
    return doc.original_bytes, doc.original_filename
