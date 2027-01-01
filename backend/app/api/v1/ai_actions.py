"""Authorised AI context, and proposals the user must confirm before anything runs."""

import json
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.ai import assist
from app.services.ai import proposals as prop
from app.services.ai import research as research_ai
from app.services.ai import retrieval
from app.services.users.service import get_settings

router = APIRouter(prefix="/ai", tags=["ai"])
MAX_PAYLOAD_CHARS = 16_000


class ProposalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=64)
    payload: dict = Field(default_factory=dict)

    @field_validator("payload")
    @classmethod
    def _bounded_size(cls, value: dict) -> dict:
        if len(json.dumps(value, separators=(",", ":"))) > MAX_PAYLOAD_CHARS:
            raise ValueError(f"The payload can be at most {MAX_PAYLOAD_CHARS} characters of JSON.")
        return value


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


class GoalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal: str = Field(min_length=1, max_length=1000)


class RequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request: str = Field(min_length=1, max_length=1000)


@router.post("/assist/tasks")
def assist_tasks(payload: GoalIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Turn a goal into task suggestions. Each becomes a proposal that needs confirmation."""
    return {"data": assist.suggest_tasks(db, ctx, payload.goal)}


@router.post("/assist/calendar")
def assist_calendar(payload: RequestIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Turn a request into a calendar event suggestion. It is saved only after confirmation."""
    tz = get_settings(db, ctx.user).timezone
    return {"data": assist.suggest_event(db, ctx, payload.request, tz)}


@router.post("/research/{report_id}/summary")
def research_summary(report_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": research_ai.summarise(db, ctx, report_id)}
