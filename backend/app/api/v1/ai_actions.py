"""Authorised AI context, and proposals the user must confirm before anything runs."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.ai import proposals as prop
from app.services.ai import retrieval

router = APIRouter(prefix="/ai", tags=["ai"])


class ProposalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=64)
    payload: dict = Field(default_factory=dict)


@router.get("/context")
def context(
    sources: Optional[str] = Query(None, max_length=200),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    names = [s.strip() for s in sources.split(",") if s.strip()] if sources else None
    return {"data": retrieval.gather(db, ctx, names)}


@router.get("/proposals")
def list_proposals(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": [prop.serialize(r) for r in prop.list_pending(db, ctx)]}}


@router.post("/proposals", status_code=201)
def propose(payload: ProposalIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    row = prop.propose(db, ctx, payload.action, payload.payload)
    return {"data": {"proposal": prop.serialize(row)}}


@router.post("/proposals/{proposal_id}/confirm")
def confirm(proposal_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"proposal": prop.serialize(prop.confirm(db, ctx, proposal_id))}}


@router.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"proposal": prop.serialize(prop.reject(db, ctx, proposal_id))}}
