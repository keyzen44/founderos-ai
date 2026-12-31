"""Trackers: tables built from templates or imported from CSV/XLSX, with typed rows.

Rules:
- Only founder and assistants (``spreadsheets:manage``) can see or change trackers.
- Values are validated against their column type on every write.
- A row is overdue when its due date is before today (in the user's time zone) and its status is not done.
"""

import csv
import datetime as dt
import io
import json
import re
from typing import Any, Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.dependencies import AuthContext
from app.models.trackers import Tracker, TrackerColumn, TrackerRow
from app.services.trackers import templates as T

MANAGE = "spreadsheets:manage"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 40
MAX_CELL = 2000
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NUMBER = re.compile(r"^-?(0|[1-9]\d*)(\.\d+)?$")
CHECKBOX_WORDS = {"yes", "no", "true", "false", "y", "n"}
OVERDUE_FILL = PatternFill("solid", fgColor="FDE2E1")


def require_manage(ctx: AuthContext) -> None:
    if MANAGE not in ctx.permissions:
        raise PermissionDenied("You do not have permission to use trackers.")


def get_tracker(db: Session, ctx: AuthContext, tracker_id: int) -> Tracker:
    require_manage(ctx)
    tracker = db.scalar(select(Tracker).where(Tracker.id == tracker_id, Tracker.deleted_at.is_(None)))
    if tracker is None:
        raise NotFoundError("Tracker not found.")
    return tracker


def list_trackers(db: Session, ctx: AuthContext) -> list[Tracker]:
    require_manage(ctx)
    return list(db.scalars(select(Tracker).where(Tracker.deleted_at.is_(None)).order_by(Tracker.updated_at.desc(), Tracker.id.desc())))


# --- reading uploads ---------------------------------------------------------

def _slug(text: str, used: set[str], index: int) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")[:50] or f"column_{index + 1}"
    key, n = base, 2
    while key in used:
        key = f"{base}_{n}"[:64]
        n += 1
    used.add(key)
    return key


def read_upload(filename: str, data: bytes) -> tuple[list[str], list[list[Any]]]:
    """Return (headers, rows) with the raw cell values. Enforces the upload limits."""
    name = (filename or "").lower()
    if not name.endswith((".csv", ".xlsx")):
        raise ValidationError("Upload a .csv or .xlsx file.", details=[{"field": "file", "message": "Unsupported file type."}])
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError("The file is larger than 10 MB.", code="FILE_TOO_LARGE", status_code=413)
    if not data:
        raise ValidationError("The file is empty.", details=[{"field": "file", "message": "Empty file."}])
    if name.endswith(".csv"):
        text = data.decode("utf-8-sig", errors="replace")
        raw_rows = [list(r) for r in csv.reader(io.StringIO(text))]
    else:
        from openpyxl import load_workbook

        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001
            raise ValidationError("Could not read this Excel file.", details=[{"field": "file", "message": "Not a valid .xlsx file."}]) from exc
        ws = wb.worksheets[0]
        raw_rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
    while raw_rows and all(v is None or str(v).strip() == "" for v in raw_rows[-1]):
        raw_rows.pop()
    if not raw_rows:
        raise ValidationError("The file has no rows.", details=[{"field": "file", "message": "No rows found."}])
    headers = raw_rows[0]
    width = max(len(headers), *(len(r) for r in raw_rows[1:])) if len(raw_rows) > 1 else len(headers)
    if width == 0 or width > MAX_COLUMNS:
        raise ValidationError(f"Use at most {MAX_COLUMNS} columns.", details=[{"field": "file", "message": "Too many columns."}])
    body = raw_rows[1:]
    if len(body) > MAX_ROWS:
        raise ValidationError(f"Use at most {MAX_ROWS} rows.", details=[{"field": "file", "message": "Too many rows."}])
    names = [str(h).strip() if h is not None and str(h).strip() else f"Column {i + 1}" for i, h in enumerate(headers + [None] * (width - len(headers)))]
    padded = [list(r) + [None] * (width - len(r)) for r in body]
    return names, padded


def _is_empty(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def infer_type(cells: list[Any]) -> str:
    values = [c for c in cells if not _is_empty(c)]
    if not values:
        return "text"
    if all(isinstance(c, bool) for c in values):
        return "checkbox"
    if all(isinstance(c, str) and c.strip().lower() in CHECKBOX_WORDS for c in values):
        return "checkbox"
    if all((isinstance(c, (int, float)) and not isinstance(c, bool)) or (isinstance(c, str) and NUMBER.match(c.strip())) for c in values):
        return "number"
    if all(isinstance(c, (dt.date, dt.datetime)) or (isinstance(c, str) and ISO_DATE.match(c.strip()) and _valid_date(c.strip())) for c in values):
        return "date"
    return "text"


def _valid_date(text: str) -> bool:
    try:
        dt.date.fromisoformat(text)
        return True
    except ValueError:
        return False


def _coerce(col_type: str, raw: Any, options: list[str]) -> Any:
    if _is_empty(raw):
        return None
    if col_type == "number":
        if isinstance(raw, bool):
            raise ValueError("Enter a number.")
        if isinstance(raw, (int, float)):
            return float(raw)
        text = str(raw).strip().replace(",", "")
        if not NUMBER.match(text):
            raise ValueError("Enter a number.")
        return float(text)
    if col_type == "date":
        if isinstance(raw, dt.datetime):
            return raw.date().isoformat()
        if isinstance(raw, dt.date):
            return raw.isoformat()
        text = str(raw).strip()
        if not _valid_date(text):
            raise ValueError("Use the date format YYYY-MM-DD.")
        return text
    if col_type == "checkbox":
        if isinstance(raw, bool):
            return raw
        text = str(raw).strip().lower()
        if text in ("yes", "true", "y", "1", "x"):
            return True
        if text in ("no", "false", "n", "0", ""):
            return False
        raise ValueError("Use yes or no.")
    text = str(raw).strip()
    if len(text) > MAX_CELL:
        raise ValueError(f"Keep text under {MAX_CELL} characters.")
    if options and text and text not in options:
        raise ValueError(f"Choose one of: {', '.join(options)}.")
    return text


def _cell_text(value: Any) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return "" if value is None else str(value)


# --- creating ----------------------------------------------------------------

def _columns_from_defs(defs: list[tuple[str, str, str, tuple[str, ...], bool]]) -> list[TrackerColumn]:
    return [
        TrackerColumn(position=i, key=k, label=label, col_type=ct, options=json.dumps(list(opts)), required=req)
        for i, (k, label, ct, opts, req) in enumerate(defs)
    ]


def create_from_template(db: Session, ctx: AuthContext, name: str, template_key: str) -> Tracker:
    require_manage(ctx)
    defs = T.template_columns(template_key)
    tracker = Tracker(name=name, template_key=template_key, created_by=ctx.user.id, columns=_columns_from_defs(defs))
    db.add(tracker)
    db.commit()
    db.refresh(tracker)
    return tracker


def preview_upload(ctx: AuthContext, filename: str, data: bytes) -> dict[str, Any]:
    require_manage(ctx)
    headers, rows = read_upload(filename, data)
    columns = []
    used: set[str] = set()
    for i, h in enumerate(headers):
        col_cells = [r[i] for r in rows]
        columns.append({"key": _slug(h, used, i), "label": h, "type": infer_type(col_cells)})
    sample = [[_cell_text(v) for v in r] for r in rows[:10]]
    return {"columns": columns, "sample": sample, "row_count": len(rows)}


def create_from_upload(db: Session, ctx: AuthContext, name: str, filename: str, data: bytes) -> Tracker:
    require_manage(ctx)
    headers, rows = read_upload(filename, data)
    used: set[str] = set()
    defs: list[tuple[str, str, str, tuple[str, ...], bool]] = []
    typed_rows: list[list[Any]] = []
    columns_cells = list(zip(*rows)) if rows else [()] * len(headers)
    for i, h in enumerate(headers):
        ct = infer_type(list(columns_cells[i]))
        defs.append((_slug(h, used, i), h[:120], ct, (), False))
    for r in rows:
        out = []
        for i, raw in enumerate(r):
            try:
                out.append(_coerce(defs[i][2], raw, []))
            except ValueError as exc:  # cannot happen after inference, but keep the row honest
                raise ValidationError(f"Row data does not fit column {defs[i][1]}: {exc}") from exc
        typed_rows.append(out)
    tracker = Tracker(name=name, template_key="", source_filename=filename[:255], created_by=ctx.user.id, columns=_columns_from_defs(defs))
    tracker.rows = [
        TrackerRow(position=n, values=json.dumps({defs[i][0]: v for i, v in enumerate(vals) if v is not None}), updated_at=utcnow(), updated_by=ctx.user.id)
        for n, vals in enumerate(typed_rows)
    ]
    db.add(tracker)
    db.commit()
    db.refresh(tracker)
    return tracker


def rename(db: Session, ctx: AuthContext, tracker: Tracker, name: str) -> Tracker:
    require_manage(ctx)
    tracker.name = name
    db.commit()
    db.refresh(tracker)
    return tracker


def delete_tracker(db: Session, ctx: AuthContext, tracker: Tracker) -> None:
    require_manage(ctx)
    tracker.deleted_at = utcnow()
    db.commit()


# --- rows ---------------------------------------------------------------------

def _columns(tracker: Tracker) -> list[tuple[str, str, str, list[str], bool]]:
    return [(c.key, c.label, c.col_type, json.loads(c.options or "[]"), c.required) for c in tracker.columns]


def _is_done(values: dict[str, Any]) -> bool:
    status = values.get("status")
    return isinstance(status, str) and status.lower() in T.DONE_VALUES


def is_overdue(tracker: Tracker, values: dict[str, Any], today: dt.date) -> bool:
    key = T.due_key([(c.key, c.col_type) for c in tracker.columns])
    if key is None or not values.get(key):
        return False
    return dt.date.fromisoformat(values[key]) < today and not _is_done(values)


def _validate_values(tracker: Tracker, patch: dict[str, Any], partial: bool) -> dict[str, Any]:
    cols = {k: (label, ct, opts, req) for k, label, ct, opts, req in _columns(tracker)}
    unknown = [k for k in patch if k not in cols]
    if unknown:
        raise ValidationError("Unknown column.", details=[{"field": unknown[0], "message": "This column is not in the tracker."}])
    errors = []
    out: dict[str, Any] = {}
    for key, (label, ct, opts, req) in cols.items():
        if key not in patch:
            continue
        try:
            value = _coerce(ct, patch[key], opts)
        except ValueError as exc:
            errors.append({"field": key, "message": f"{label}: {exc}"})
            continue
        if value is None and req:
            errors.append({"field": key, "message": f"{label} is required."})
            continue
        out[key] = value
    if not partial:
        for key, (label, ct, opts, req) in cols.items():
            if req and key not in patch:
                errors.append({"field": key, "message": f"{label} is required."})
    if errors:
        raise ValidationError("Check the highlighted values.", details=errors)
    return out


def add_row(db: Session, ctx: AuthContext, tracker: Tracker, values: dict[str, Any]) -> TrackerRow:
    require_manage(ctx)
    if len(tracker.rows) >= MAX_ROWS:
        raise ValidationError(f"A tracker holds at most {MAX_ROWS} rows.", details=[{"field": "values", "message": "Row limit reached."}])
    clean = _validate_values(tracker, values, partial=False)
    row = TrackerRow(
        tracker_id=tracker.id,
        position=(max((r.position for r in tracker.rows), default=-1) + 1),
        values=json.dumps(clean),
        updated_at=utcnow(),
        updated_by=ctx.user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(tracker)
    return row


def update_row(db: Session, ctx: AuthContext, tracker: Tracker, row_id: int, patch: dict[str, Any]) -> TrackerRow:
    require_manage(ctx)
    row = next((r for r in tracker.rows if r.id == row_id), None)
    if row is None:
        raise NotFoundError("Row not found.")
    clean = _validate_values(tracker, patch, partial=True)
    values = json.loads(row.values or "{}")
    values.update(clean)
    cols = {c.key: c for c in tracker.columns}
    for key in list(values):
        if values[key] is None and cols[key].required:
            raise ValidationError("Check the highlighted values.", details=[{"field": key, "message": f"{cols[key].label} is required."}])
    row.values = json.dumps({k: v for k, v in values.items() if v is not None})
    row.updated_at = utcnow()
    row.updated_by = ctx.user.id
    db.commit()
    db.expire_all()
    return row


def delete_row(db: Session, ctx: AuthContext, tracker: Tracker, row_id: int) -> None:
    require_manage(ctx)
    row = next((r for r in tracker.rows if r.id == row_id), None)
    if row is None:
        raise NotFoundError("Row not found.")
    db.delete(row)
    db.commit()
    db.expire_all()


# --- query, summaries, export -------------------------------------------------

def _matches(values: dict[str, Any], q: str) -> bool:
    needle = q.lower()
    return any(needle in _cell_text(v).lower() for v in values.values())


def query_rows(
    tracker: Tracker,
    today: dt.date,
    *,
    q: Optional[str] = None,
    filter_key: Optional[str] = None,
    filter_value: Optional[str] = None,
    only_overdue: bool = False,
    sort_key: Optional[str] = None,
    descending: bool = False,
) -> list[tuple[TrackerRow, dict[str, Any], bool]]:
    cols = {k: ct for k, _, ct, _, _ in _columns(tracker)}
    if filter_key and filter_key not in cols:
        raise ValidationError("Unknown filter column.", details=[{"field": "filter_key", "message": "Choose a listed column."}])
    if sort_key and sort_key not in cols:
        raise ValidationError("Unknown sort column.", details=[{"field": "sort", "message": "Choose a listed column."}])
    items = []
    for row in tracker.rows:
        values = json.loads(row.values or "{}")
        if q and not _matches(values, q):
            continue
        if filter_key and filter_value is not None:
            if _cell_text(values.get(filter_key, "")).lower() != filter_value.strip().lower():
                continue
        overdue = is_overdue(tracker, values, today)
        if only_overdue and not overdue:
            continue
        items.append((row, values, overdue))
    if sort_key:
        def sort_value(item):
            v = item[1].get(sort_key)
            if v is None:
                return (1, 0)
            if isinstance(v, str):
                return (0, v.lower())
            return (0, v)
        items.sort(key=sort_value, reverse=descending)
        # Keep blanks last in both directions.
        items.sort(key=lambda it: it[1].get(sort_key) is None)
    return items


def serialize_row(row: TrackerRow, values: dict[str, Any], overdue: bool) -> dict[str, Any]:
    return {"id": row.id, "position": row.position, "values": values, "overdue": overdue}


def summary(tracker: Tracker, items: list[tuple[TrackerRow, dict[str, Any], bool]], chart_by: Optional[str]) -> dict[str, Any]:
    cols = _columns(tracker)
    status_counts: dict[str, int] = {}
    totals: dict[str, float] = {}
    for key, label, ct, opts, _ in cols:
        if ct == "number":
            totals[key] = 0.0
    for _, values, _ in items:
        if "status" in {c[0] for c in cols}:
            s = _cell_text(values.get("status")) or "(blank)"
            status_counts[s] = status_counts.get(s, 0) + 1
        for key in totals:
            if values.get(key) is not None:
                totals[key] += values[key]
    chart: list[dict[str, Any]] = []
    if chart_by:
        counts: dict[str, int] = {}
        for _, values, _ in items:
            label = _cell_text(values.get(chart_by)) or "(blank)"
            counts[label] = counts.get(label, 0) + 1
        chart = [{"label": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:12]]
    return {
        "row_count": len(items),
        "overdue_count": sum(1 for _, _, o in items if o),
        "status_counts": status_counts,
        "totals": {k: round(v, 2) for k, v in totals.items()},
        "chart": chart,
    }


def serialize_tracker(tracker: Tracker) -> dict[str, Any]:
    return {
        "id": tracker.id,
        "name": tracker.name,
        "template_key": tracker.template_key,
        "source_filename": tracker.source_filename,
        "created_by": {"id": tracker.author.id, "full_name": tracker.author.full_name} if tracker.author else None,
        "updated_at": as_utc(tracker.updated_at).isoformat() if tracker.updated_at else None,
        "columns": [
            {"key": k, "label": label, "type": ct, "options": opts, "required": req} for k, label, ct, opts, req in _columns(tracker)
        ],
        "row_count": len(tracker.rows),
    }


def export_xlsx(tracker: Tracker, today: dt.date) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = (tracker.name or "Tracker")[:31]
    cols = _columns(tracker)
    ws.append([label for _, label, _, _, _ in cols])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for row, values, overdue in query_rows(tracker, today):
        out = []
        for key, _, ct, _, _ in cols:
            v = values.get(key)
            if v is None:
                out.append(None)
            elif ct == "date":
                out.append(dt.date.fromisoformat(v))
            elif ct == "checkbox":
                out.append("Yes" if v else "No")
            else:
                out.append(v)
        ws.append(out)
        if overdue:
            for cell in ws[ws.max_row]:
                cell.fill = OVERDUE_FILL
    for i, (key, _, ct, _, _) in enumerate(cols, start=1):
        letter = ws.cell(row=1, column=i).column_letter
        ws.column_dimensions[letter].width = 18
        if ct == "date":
            for r in range(2, ws.max_row + 1):
                ws.cell(row=r, column=i).number_format = "yyyy-mm-dd"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
