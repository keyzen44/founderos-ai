"""AI status and setup information. Never returns API keys or prompt text."""

from fastapi import APIRouter, Depends

from app.dependencies import AuthContext, get_auth_context
from app.services.ai import service as svc

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
def status(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"data": svc.status()}
