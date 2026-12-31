"""Founder dashboard endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.dashboard.service import briefing_status, build_dashboard
from app.services.users.service import get_settings

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = get_settings(db, ctx.user).timezone
    return {"data": build_dashboard(db, ctx, tz)}


@router.get("/briefing")
def briefing(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"data": briefing_status()}
