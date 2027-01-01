"""Scheduled workflows: settings, manual runs, execution history and retries (founder only)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.automations import service as svc

router = APIRouter(prefix="/automations", tags=["automations"])


class AutomationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: Optional[bool] = None
    hour_utc: Optional[int] = Field(default=None, ge=0, le=23)


@router.get("")
def list_workflows(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": svc.list_all(db, ctx)}}


@router.patch("/{key}")
def patch_workflow(key: str, payload: AutomationPatch, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"automation": svc.update(db, ctx, key, payload.enabled, payload.hour_utc)}}


@router.get("/{key}/executions")
def executions(key: str, limit: int = Query(50, ge=1, le=100), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": svc.executions(db, ctx, key, limit)}}


@router.post("/{key}/run", status_code=201)
def run(key: str, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"execution": svc.serialize_run(svc.run_now(db, ctx, key))}}


@router.post("/executions/{run_id}/retry", status_code=201)
def retry(run_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"execution": svc.serialize_run(svc.retry(db, ctx, run_id))}}
