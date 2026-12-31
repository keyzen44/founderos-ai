"""Signed-in user's own notifications: list, unread count, mark read."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.notifications import service as svc

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    unread: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    rows = svc.list_for(db, ctx, unread_only=unread, limit=limit)
    return {"data": {"items": [svc.serialize(r) for r in rows], "unread_count": svc.unread_count(db, ctx)}}


@router.get("/unread-count")
def unread(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"unread_count": svc.unread_count(db, ctx)}}


@router.post("/read-all")
def read_all(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"marked": svc.mark_all_read(db, ctx)}}


@router.post("/{notification_id}/read")
def read_one(notification_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"notification": svc.serialize(svc.mark_read(db, ctx, notification_id))}}
