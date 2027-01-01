"""Approval centre routes."""

from typing import Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.approvals import service as svc

router = APIRouter(prefix="/approvals", tags=["approvals"])
MAX_CHANGE_VALUE = 500


class SubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_type: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=4000)
    target_type: Optional[str] = Field(default=None, max_length=16)
    target_id: Optional[int] = Field(default=None, gt=0)
    changes: Optional[Dict[str, str]] = Field(default=None, max_length=10)

    @field_validator("changes")
    @classmethod
    def _bounded_values(cls, value: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        if value is not None and any(len(v) > MAX_CHANGE_VALUE for v in value.values()):
            raise ValueError(f"Each change value can be at most {MAX_CHANGE_VALUE} characters.")
        return value


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: str = Field(min_length=1, max_length=16)
    comment: str = Field(default="", max_length=2000)


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=2000)


@router.get("/types")
def types(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"data": {"types": [{"value": k, "label": v} for k, v in svc.TYPES.items()]}}


@router.get("")
def list_all(
    status: Optional[str] = Query(None, max_length=16),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    rows = svc.list_for(db, ctx, status)
    return {"data": {"items": [svc.serialize(db, r) for r in rows]}}


@router.post("", status_code=201)
def submit(payload: SubmitIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    row = svc.submit(db, ctx, payload.approval_type, payload.title, payload.summary, payload.target_type, payload.target_id, payload.changes)
    return {"data": {"approval": svc.serialize(db, row)}}


@router.get("/{approval_id}")
def get_one(approval_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"approval": svc.serialize(db, svc.get(db, ctx, approval_id))}}


@router.post("/{approval_id}/decision")
def decide(approval_id: int, payload: DecisionIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    row = svc.decide(db, ctx, approval_id, payload.decision, payload.comment)
    return {"data": {"approval": svc.serialize(db, row)}}


@router.post("/{approval_id}/comments", status_code=201)
def add_comment(approval_id: int, payload: CommentIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    event = svc.comment(db, ctx, approval_id, payload.body)
    return {"data": {"event": svc.serialize_event(db, event)}}


@router.get("/{approval_id}/history")
def history(approval_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    events = svc.history(db, ctx, approval_id)
    return {"data": {"items": [svc.serialize_event(db, e) for e in events]}}
