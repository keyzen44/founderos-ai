"""AI status and setup information. Never returns API keys or prompt text."""

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.services.ai import service as svc
from app.services.ai import history as ai_history
from app.services.ai import settings as ai_settings

router = APIRouter(prefix="/ai", tags=["ai"])


class SettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Optional[str] = Field(default=None, max_length=16)
    model: Optional[str] = Field(default=None, max_length=100)
    base_url: Optional[str] = Field(default=None, max_length=200)
    timeout_seconds: Optional[int] = Field(default=None, ge=1, le=600)


@router.get("/status")
def status(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": svc.status(db)}


@router.get("/history")
def history(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """The user's own assistant runs and suggestion outcomes. No prompts or suggested text."""
    return {"data": {"items": ai_history.list_history(db, ctx)}}


@router.get("/settings")
def get_settings_view(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": ai_settings.current(db, ctx)}


@router.put("/settings")
def put_settings(payload: SettingsIn, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": ai_settings.update(db, ctx, payload.model_dump(exclude_none=True))}
