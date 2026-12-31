"""Presentation builder. Slides hold only what the user enters.

No statistic is invented: charts and tables need data typed or imported by the user, and the
agenda is built from the titles of the user's own slides. Empty parts are flagged, not filled in.
"""

import io
import json
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.core.time import utcnow
from app.core.work import DECK_THEMES, SLIDE_KINDS
from app.dependencies import AuthContext
from app.models.presentations import Presentation, Slide

MANAGE = "presentations:manage"
MAX_SLIDES = 40
MAX_BULLETS = 12
MAX_BULLET = 300
MAX_TABLE_ROWS = 10
MAX_TABLE_COLS = 6
MAX_CHART_POINTS = 10

THEMES: dict[str, dict[str, str]] = {
    "ink": {"label": "Ink", "title": "1E2A44", "accent": "4F46E5", "text": "1F2937", "muted": "6B7280", "band": "EEF2FF"},
    "harbour": {"label": "Harbour", "title": "0F3D3E", "accent": "0F766E", "text": "1F2937", "muted": "6B7280", "band": "ECFDF5"},
    "mono": {"label": "Mono", "title": "111827", "accent": "334155", "text": "1F2937", "muted": "6B7280", "band": "F3F4F6"},
}
KIND_LABELS = {
    "title": "Title", "agenda": "Agenda", "content": "Content", "findings": "Findings",
    "recommendations": "Recommendations", "conclusion": "Conclusion", "table": "Table", "chart": "Chart",
}


def require_manage(ctx: AuthContext) -> None:
    if MANAGE not in ctx.permissions:
        raise PermissionDenied("You do not have permission to create presentations.")


def get_presentation(db: Session, ctx: AuthContext, deck_id: int) -> Presentation:
    require_manage(ctx)
    deck = db.scalar(select(Presentation).where(Presentation.id == deck_id, Presentation.deleted_at.is_(None)))
    if deck is None:
        raise NotFoundError("Presentation not found.")
    return deck


def list_presentations(db: Session, ctx: AuthContext) -> list[Presentation]:
    require_manage(ctx)
    return list(db.scalars(select(Presentation).where(Presentation.deleted_at.is_(None)).order_by(Presentation.updated_at.desc(), Presentation.id.desc())))


def create_presentation(db: Session, ctx: AuthContext, title: str, subtitle: str, theme: str) -> Presentation:
    require_manage(ctx)
    if theme not in DECK_THEMES:
        raise ValidationError("Choose a listed theme.", details=[{"field": "theme", "message": "Choose a listed theme."}])
    deck = Presentation(title=title, subtitle=subtitle, theme=theme, created_by=ctx.user.id)
    deck.slides = [Slide(position=0, kind="title", title=title, body=subtitle, bullets="[]", table="", chart="")]
    db.add(deck)
    db.commit()
    db.refresh(deck)
    return deck


def update_presentation(db: Session, ctx: AuthContext, deck: Presentation, data: dict[str, Any]) -> Presentation:
    require_manage(ctx)
    if data.get("title") is not None:
        title = data["title"].strip()
        if not title:
            raise ValidationError("Give the presentation a title.", details=[{"field": "title", "message": "Required."}])
        deck.title = title[:200]
    if data.get("subtitle") is not None:
        deck.subtitle = data["subtitle"].strip()[:200]
    if data.get("theme") is not None:
        if data["theme"] not in DECK_THEMES:
            raise ValidationError("Choose a listed theme.", details=[{"field": "theme", "message": "Choose a listed theme."}])
        deck.theme = data["theme"]
    db.commit()
    db.refresh(deck)
    return deck


def delete_presentation(db: Session, ctx: AuthContext, deck: Presentation) -> None:
    require_manage(ctx)
    deck.deleted_at = utcnow()
    db.commit()


# --- slides -------------------------------------------------------------------

def _clean_bullets(items: Any) -> list[str]:
    if items is None:
        return []
    if not isinstance(items, list):
        raise ValidationError("Bullets must be a list.", details=[{"field": "bullets", "message": "Use one line per bullet."}])
    out = [str(i).strip() for i in items if str(i).strip()]
    if len(out) > MAX_BULLETS:
        raise ValidationError(f"Use at most {MAX_BULLETS} bullets on one slide.", details=[{"field": "bullets", "message": "Too many bullets."}])
    if any(len(b) > MAX_BULLET for b in out):
        raise ValidationError(f"Keep each bullet under {MAX_BULLET} characters.", details=[{"field": "bullets", "message": "Bullet too long."}])
    return out


def _clean_table(data: Any) -> dict[str, Any]:
    if data is None:
        return {}
    headers = [str(h).strip() for h in data.get("headers", [])]
    rows = data.get("rows", [])
    if not headers and not rows:
        return {}
    if not 1 <= len(headers) <= MAX_TABLE_COLS:
        raise ValidationError(f"Use 1 to {MAX_TABLE_COLS} columns.", details=[{"field": "table", "message": "Check the columns."}])
    if len(rows) > MAX_TABLE_ROWS:
        raise ValidationError(f"Use at most {MAX_TABLE_ROWS} rows on one slide.", details=[{"field": "table", "message": "Too many rows."}])
    clean_rows = []
    for r in rows:
        if len(r) != len(headers):
            raise ValidationError("Every row must have one value per column.", details=[{"field": "table", "message": "Row length does not match the columns."}])
        clean_rows.append([str(c).strip()[:200] for c in r])
    return {"headers": headers, "rows": clean_rows}


def _clean_chart(data: Any) -> dict[str, Any]:
    if data is None:
        return {}
    labels = [str(x).strip()[:60] for x in data.get("labels", [])]
    raw_values = data.get("values", [])
    if not labels and not raw_values:
        return {}
    if len(labels) != len(raw_values) or not 1 <= len(labels) <= MAX_CHART_POINTS:
        raise ValidationError(f"Chart needs 1 to {MAX_CHART_POINTS} labels with one value each.", details=[{"field": "chart", "message": "Labels and values must match."}])
    try:
        values = [float(v) for v in raw_values]
    except (TypeError, ValueError) as exc:
        raise ValidationError("Chart values must be numbers.", details=[{"field": "chart", "message": "Use numbers only."}]) from exc
    return {"title": str(data.get("title", "")).strip()[:120], "labels": labels, "values": values}


def _apply(slide: Slide, data: dict[str, Any]) -> None:
    if "kind" in data and data["kind"] is not None:
        if data["kind"] not in SLIDE_KINDS:
            raise ValidationError("Choose a listed slide type.", details=[{"field": "kind", "message": "Choose a listed slide type."}])
        slide.kind = data["kind"]
    if "title" in data and data["title"] is not None:
        slide.title = data["title"].strip()[:200]
    if "body" in data and data["body"] is not None:
        slide.body = data["body"].strip()[:2000]
    if "bullets" in data and data["bullets"] is not None:
        slide.bullets = json.dumps(_clean_bullets(data["bullets"]))
    if "table" in data and data["table"] is not None:
        slide.table = json.dumps(_clean_table(data["table"]))
    if "chart" in data and data["chart"] is not None:
        slide.chart = json.dumps(_clean_chart(data["chart"]))


def add_slide(db: Session, ctx: AuthContext, deck: Presentation, data: dict[str, Any]) -> Slide:
    require_manage(ctx)
    if len(deck.slides) >= MAX_SLIDES:
        raise ValidationError(f"A presentation holds at most {MAX_SLIDES} slides.", details=[{"field": "kind", "message": "Slide limit reached."}])
    slide = Slide(presentation_id=deck.id, position=len(deck.slides), kind="content", title="", body="", bullets="[]", table="", chart="")
    _apply(slide, data)
    db.add(slide)
    db.commit()
    db.expire_all()
    return slide


def _slide(deck: Presentation, slide_id: int) -> Slide:
    s = next((x for x in deck.slides if x.id == slide_id), None)
    if s is None:
        raise NotFoundError("Slide not found.")
    return s


def update_slide(db: Session, ctx: AuthContext, deck: Presentation, slide_id: int, data: dict[str, Any]) -> Slide:
    require_manage(ctx)
    slide = _slide(deck, slide_id)
    _apply(slide, data)
    db.commit()
    db.expire_all()
    return slide


def delete_slide(db: Session, ctx: AuthContext, deck: Presentation, slide_id: int) -> None:
    require_manage(ctx)
    slide = _slide(deck, slide_id)
    if len(deck.slides) <= 1:
        raise ValidationError("A presentation needs at least one slide.", details=[{"field": "id", "message": "Keep at least one slide."}])
    db.delete(slide)
    db.commit()
    db.expire_all()


def move_slide(db: Session, ctx: AuthContext, deck: Presentation, slide_id: int, direction: str) -> None:
    require_manage(ctx)
    if direction not in ("up", "down"):
        raise ValidationError("Choose up or down.", details=[{"field": "direction", "message": "Choose up or down."}])
    ordered = list(deck.slides)
    i = next(n for n, s in enumerate(ordered) if s.id == slide_id) if any(s.id == slide_id for s in ordered) else None
    if i is None:
        raise NotFoundError("Slide not found.")
    j = i - 1 if direction == "up" else i + 1
    if 0 <= j < len(ordered):
        ordered[i], ordered[j] = ordered[j], ordered[i]
        for n, s in enumerate(ordered):
            s.position = n
        db.commit()
    db.expire_all()


# --- preview and export -------------------------------------------------------

def _loads(text: str, default: Any) -> Any:
    return json.loads(text) if text else default


def _agenda_items(deck: Presentation) -> list[str]:
    return [s.title for s in deck.slides if s.kind not in ("title", "agenda") and s.title]


def preview(deck: Presentation) -> list[dict[str, Any]]:
    out = []
    for n, s in enumerate(deck.slides):
        bullets = _loads(s.bullets, [])
        table = _loads(s.table, {})
        chart = _loads(s.chart, {})
        warnings = []
        if s.kind == "agenda" and not bullets:
            bullets = _agenda_items(deck)
            if not bullets:
                warnings.append("The agenda fills in from your slide titles.")
        if s.kind == "table" and not table:
            warnings.append("No table data yet. Add headers and rows.")
        if s.kind == "chart" and not chart:
            warnings.append("No chart data yet. Enter labels and values.")
        if s.kind not in ("table", "chart") and not (s.body or bullets):
            warnings.append("This slide has no text yet.")
        out.append({
            "id": s.id, "position": n, "kind": s.kind, "kind_label": KIND_LABELS.get(s.kind, s.kind),
            "title": s.title, "body": s.body, "bullets": bullets, "table": table, "chart": chart,
            "warnings": warnings,
        })
    return out


def _rgb(hex_text: str):
    from pptx.dml.color import RGBColor

    return RGBColor.from_string(hex_text)


def export_pptx(deck: Presentation) -> bytes:
    from pptx import Presentation as PptxDeck
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.util import Emu, Inches, Pt

    theme = THEMES[deck.theme]
    prs = PptxDeck()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total = len(deck.slides)
    slides = preview(deck)

    def textbox(slide, x, y, w, h, text, size, color, bold=False):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = text
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = _rgb(color)
        return box

    for n, item in enumerate(slides, start=1):
        slide = prs.slides.add_slide(blank)
        bar = slide.shapes.add_shape(1, 0, 0, prs.slide_width, Emu(91440))
        bar.fill.solid()
        bar.fill.fore_color.rgb = _rgb(theme["accent"])
        bar.line.fill.background()

        if item["kind"] == "title":
            textbox(slide, 0.9, 2.4, 11.5, 1.6, item["title"] or deck.title, 44, theme["title"], bold=True)
            if item["body"]:
                textbox(slide, 0.9, 4.0, 11.5, 0.9, item["body"], 20, theme["muted"])
        else:
            textbox(slide, 0.7, 0.5, 12, 0.9, item["title"] or KIND_LABELS.get(item["kind"], ""), 30, theme["title"], bold=True)
            body_top = 1.6
            if item["kind"] in ("table",) and item["table"]:
                headers, rows = item["table"]["headers"], item["table"]["rows"]
                shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(0.8), Inches(body_top), Inches(11.7), Inches(0.5 * (len(rows) + 1)))
                table = shape.table
                for c, h in enumerate(headers):
                    table.cell(0, c).text = h
                for r, row in enumerate(rows, start=1):
                    for c, v in enumerate(row):
                        table.cell(r, c).text = v
                for r in range(len(rows) + 1):
                    for c in range(len(headers)):
                        for p in table.cell(r, c).text_frame.paragraphs:
                            p.font.size = Pt(16)
                            p.font.bold = r == 0
            elif item["kind"] == "chart" and item["chart"]:
                data = CategoryChartData()
                data.categories = item["chart"]["labels"]
                data.add_series(item["chart"]["title"] or "Values", item["chart"]["values"])
                frame = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.8), Inches(body_top), Inches(11.7), Inches(5.2), data)
                frame.chart.has_legend = False
                frame.chart.plots[0].has_data_labels = True
            elif item["bullets"]:
                box = slide.shapes.add_textbox(Inches(0.9), Inches(body_top), Inches(11.5), Inches(5.0))
                tf = box.text_frame
                tf.word_wrap = True
                for i, line in enumerate(item["bullets"]):
                    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    p.text = f"•  {line}"
                    p.font.size = Pt(22)
                    p.font.color.rgb = _rgb(theme["text"])
                    p.space_after = Pt(10)
            elif item["body"]:
                textbox(slide, 0.9, body_top, 11.5, 4.5, item["body"], 22, theme["text"])
        textbox(slide, 11.6, 6.9, 1.4, 0.4, f"{n} / {total}", 11, theme["muted"])

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def serialize(deck: Presentation) -> dict[str, Any]:
    return {
        "id": deck.id,
        "title": deck.title,
        "subtitle": deck.subtitle,
        "theme": deck.theme,
        "theme_label": THEMES[deck.theme]["label"],
        "author": {"id": deck.author.id, "full_name": deck.author.full_name} if deck.author else None,
        "updated_at": deck.updated_at.isoformat() if deck.updated_at else None,
        "slide_count": len(deck.slides),
        "slides": preview(deck),
    }


def catalogue() -> dict[str, Any]:
    return {
        "kinds": [{"key": k, "label": KIND_LABELS[k]} for k in SLIDE_KINDS],
        "themes": [{"key": k, "label": v["label"]} for k, v in THEMES.items()],
    }
