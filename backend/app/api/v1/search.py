"""Global search and quick suggestions."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import PermissionDenied
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.search import service as svc

router = APIRouter(prefix="/search", tags=["search"])


def _require(ctx: AuthContext) -> None:
    if "search:read" not in ctx.permissions:
        raise PermissionDenied("You do not have permission to search.")


@router.get("")
def search(
    q: str = Query(..., max_length=svc.MAX_QUERY),
    categories: Optional[str] = Query(None, max_length=200),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    _require(ctx)
    chosen = [c.strip() for c in categories.split(",") if c.strip()] if categories else None
    return {"data": svc.search(db, ctx, q, chosen)}


@router.get("/suggest")
def suggest(q: str = Query(..., max_length=svc.MAX_QUERY), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    _require(ctx)
    return {"data": {"suggestions": svc.suggest(db, ctx, q)}}
