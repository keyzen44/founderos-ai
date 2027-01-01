"""Excel manager: trackers from templates or CSV/XLSX uploads."""

import datetime as dt
import json
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.time import utcnow
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.trackers import RowIn, RowPatch, TrackerIn, TrackerRename
from app.services.trackers import service as svc
from app.services.trackers.templates import catalogue
from app.services.documents.exports import safe_name
from app.services.users.service import get_settings

router = APIRouter(prefix="/trackers", tags=["trackers"])


def _today(db: Session, ctx: AuthContext) -> dt.date:
    return utcnow().astimezone(ZoneInfo(get_settings(db, ctx.user).timezone)).date()


def _detail(db: Session, ctx: AuthContext, tracker, q, filter_key, filter_value, only_overdue, sort, desc, chart_by) -> dict:
    today = _today(db, ctx)
    items = svc.query_rows(
        tracker, today, q=q, filter_key=filter_key, filter_value=filter_value,
        only_overdue=only_overdue, sort_key=sort, descending=desc,
    )
    return {
        "tracker": svc.serialize_tracker(tracker),
        "rows": [svc.serialize_row(r, v, o) for r, v, o in items],
        "summary": svc.summary(tracker, items, chart_by),
        "today": today.isoformat(),
    }


@router.get("/catalogue")
def templates(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    svc.require_manage(ctx)
    return {"data": {"templates": catalogue()}}


@router.get("")
def list_all(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": [svc.serialize_tracker(t) for t in svc.list_trackers(db, ctx)]}}


@router.post("", status_code=201)
def create(payload: TrackerIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tracker = svc.create_from_template(db, ctx, payload.name, payload.template_key)
    return {"data": {"tracker": svc.serialize_tracker(tracker)}}


@router.post("/preview")
def preview(file: UploadFile = File(...), ctx: AuthContext = Depends(get_auth_context)) -> dict:
    data = file.file.read(svc.MAX_UPLOAD_BYTES + 1)
    return {"data": svc.preview_upload(ctx, file.filename or "", data)}


@router.post("/import", status_code=201)
def import_file(
    file: UploadFile = File(...),
    name: str = Query(..., min_length=1, max_length=120),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    svc.require_manage(ctx)
    data = file.file.read(svc.MAX_UPLOAD_BYTES + 1)
    tracker = svc.create_from_upload(db, ctx, name.strip() or "Imported tracker", file.filename or "", data)
    return {"data": {"tracker": svc.serialize_tracker(tracker)}}


@router.get("/{tracker_id}")
def get_one(
    tracker_id: int,
    q: Optional[str] = Query(None, max_length=120),
    filter_key: Optional[str] = Query(None, max_length=64),
    filter_value: Optional[str] = Query(None, max_length=120),
    overdue: bool = Query(False),
    sort: Optional[str] = Query(None, max_length=64),
    desc: bool = Query(False),
    chart_by: Optional[str] = Query(None, max_length=64),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    return {"data": _detail(db, ctx, tracker, q, filter_key, filter_value, overdue, sort, desc, chart_by)}


@router.patch("/{tracker_id}")
def rename(tracker_id: int, payload: TrackerRename, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    return {"data": {"tracker": svc.serialize_tracker(svc.rename(db, ctx, tracker, payload.name))}}


@router.delete("/{tracker_id}")
def delete(tracker_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    svc.delete_tracker(db, ctx, tracker)
    return {"data": {"status": "deleted"}}


@router.post("/{tracker_id}/rows", status_code=201)
def add_row(tracker_id: int, payload: RowIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    row = svc.add_row(db, ctx, tracker, payload.values)
    values = json.loads(row.values)
    overdue = svc.is_overdue(tracker, values, _today(db, ctx))
    return {"data": {"row": svc.serialize_row(row, values, overdue)}}


@router.patch("/{tracker_id}/rows/{row_id}")
def update_row(tracker_id: int, row_id: int, payload: RowPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    row = svc.update_row(db, ctx, tracker, row_id, payload.values)
    values = json.loads(row.values)
    tracker = svc.get_tracker(db, ctx, tracker_id)
    overdue = svc.is_overdue(tracker, values, _today(db, ctx))
    return {"data": {"row": svc.serialize_row(row, values, overdue)}}


@router.delete("/{tracker_id}/rows/{row_id}")
def delete_row(tracker_id: int, row_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    svc.delete_row(db, ctx, tracker, row_id)
    return {"data": {"status": "deleted"}}


@router.get("/{tracker_id}/export")
def export(tracker_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    tracker = svc.get_tracker(db, ctx, tracker_id)
    content = svc.export_xlsx(tracker, _today(db, ctx))
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{safe_name(tracker.name)}.xlsx"', "Cache-Control": "no-store"},
    )
