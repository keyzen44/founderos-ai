"""Signed-in user's own notifications: list, unread count, mark read."""

from typing import Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.notifications import service as svc

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    unread: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    priority: Optional[str] = Query(None, description="Show this priority and above: low, normal, high or urgent."),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    rows = svc.list_for(db, ctx, unread_only=unread, limit=limit, min_priority=priority)
    return {"data": {"items": [svc.serialize(r) for r in rows], "unread_count": svc.unread_count(db, ctx)}}


class PreferencesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kinds: Dict[str, bool]


@router.get("/preferences")
def get_preferences(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": svc.preferences(db, ctx)}}


@router.put("/preferences")
def put_preferences(payload: PreferencesIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": svc.set_preferences(db, ctx, payload.kinds)}}


@router.get("/unread-count")
def unread(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"unread_count": svc.unread_count(db, ctx)}}


@router.post("/read-all")
def read_all(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"marked": svc.mark_all_read(db, ctx)}}


@router.post("/{notification_id}/read")
def read_one(notification_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"notification": svc.serialize(svc.mark_read(db, ctx, notification_id))}}
