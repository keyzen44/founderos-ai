"""Presentation builder: decks, slides, preview and PPTX export."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.presentations import DeckIn, DeckPatch, MoveIn, SlideIn, SlidePatch
from app.services.documents.exports import safe_name
from app.services.presentations import service as svc

router = APIRouter(prefix="/presentations", tags=["presentations"])
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


@router.get("/catalogue")
def catalogue(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    svc.require_manage(ctx)
    return {"data": svc.catalogue()}


@router.get("")
def list_all(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    decks = svc.list_presentations(db, ctx)
    return {"data": {"items": [{"id": d.id, "title": d.title, "theme_label": svc.THEMES[d.theme]["label"], "slide_count": len(d.slides), "updated_at": d.updated_at.isoformat() if d.updated_at else None} for d in decks]}}


@router.post("", status_code=201)
def create(payload: DeckIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    deck = svc.create_presentation(db, ctx, payload.title, payload.subtitle.strip(), payload.theme)
    return {"data": {"presentation": svc.serialize(deck)}}


@router.get("/{deck_id}")
def get_one(deck_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"presentation": svc.serialize(svc.get_presentation(db, ctx, deck_id))}}


@router.patch("/{deck_id}")
def update(deck_id: int, payload: DeckPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    deck = svc.get_presentation(db, ctx, deck_id)
    deck = svc.update_presentation(db, ctx, deck, payload.model_dump(exclude_unset=True))
    return {"data": {"presentation": svc.serialize(deck)}}


@router.delete("/{deck_id}")
def delete(deck_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    svc.delete_presentation(db, ctx, svc.get_presentation(db, ctx, deck_id))
    return {"data": {"status": "deleted"}}


@router.post("/{deck_id}/slides", status_code=201)
def add_slide(deck_id: int, payload: SlideIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    deck = svc.get_presentation(db, ctx, deck_id)
    svc.add_slide(db, ctx, deck, payload.model_dump(exclude_unset=True))
    return {"data": {"presentation": svc.serialize(svc.get_presentation(db, ctx, deck_id))}}


@router.patch("/{deck_id}/slides/{slide_id}")
def update_slide(deck_id: int, slide_id: int, payload: SlidePatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    deck = svc.get_presentation(db, ctx, deck_id)
    svc.update_slide(db, ctx, deck, slide_id, payload.model_dump(exclude_unset=True))
    return {"data": {"presentation": svc.serialize(svc.get_presentation(db, ctx, deck_id))}}


@router.delete("/{deck_id}/slides/{slide_id}")
def delete_slide(deck_id: int, slide_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    deck = svc.get_presentation(db, ctx, deck_id)
    svc.delete_slide(db, ctx, deck, slide_id)
    return {"data": {"presentation": svc.serialize(svc.get_presentation(db, ctx, deck_id))}}


@router.post("/{deck_id}/slides/{slide_id}/move")
def move(deck_id: int, slide_id: int, payload: MoveIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    deck = svc.get_presentation(db, ctx, deck_id)
    svc.move_slide(db, ctx, deck, slide_id, payload.direction)
    return {"data": {"presentation": svc.serialize(svc.get_presentation(db, ctx, deck_id))}}


@router.get("/{deck_id}/export")
def export(deck_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    deck = svc.get_presentation(db, ctx, deck_id)
    return Response(
        content=svc.export_pptx(deck),
        media_type=PPTX,
        headers={"Content-Disposition": f'attachment; filename="{safe_name(deck.title)}.pptx"', "Cache-Control": "no-store"},
    )
