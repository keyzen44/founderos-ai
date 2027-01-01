"""Profile, preferences and team management endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_auth_context, require_permission
from app.schemas.auth import UserOut
from app.schemas.users import ChangePasswordIn, ProfileUpdateIn, RoleChangeIn, SettingsIn, SettingsOut
from app.services.auth.service import change_password
from app.services.users.service import assignable_users, change_user_role, get_settings, list_users, update_profile, update_settings

router = APIRouter(prefix="/users", tags=["users"])


def _client_ip(request: Request) -> Optional[str]:
    return request.client.host if request.client else None


@router.get("")
def list_all(
    ctx: AuthContext = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> dict:
    return {"data": {"items": [UserOut.from_user(u).model_dump(mode="json") for u in list_users(db)]}}


@router.get("/assignable")
def assignable(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Active team members that a task can be assigned to. Needs no team-admin rights."""
    return {"data": {"items": [{"id": u.id, "full_name": u.full_name, "role": u.role.name} for u in assignable_users(db)]}}


@router.patch("/me")
def update_me(
    payload: ProfileUpdateIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    user = update_profile(db, user=ctx.user, full_name=payload.full_name)
    return {"data": {"user": UserOut.from_user(user).model_dump(mode="json")}}


@router.put("/me/password")
def change_my_password(
    payload: ChangePasswordIn,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    change_password(
        db,
        user=ctx.user,
        current_session_id=ctx.session_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip=_client_ip(request),
    )
    return {"data": {"status": "password_changed"}}


@router.get("/me/settings")
def read_my_settings(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    row = get_settings(db, ctx.user)
    return {"data": SettingsOut(timezone=row.timezone).model_dump()}


@router.put("/me/settings")
def write_my_settings(
    payload: SettingsIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    row = update_settings(db, user=ctx.user, timezone_name=payload.timezone)
    return {"data": SettingsOut(timezone=row.timezone).model_dump()}


@router.patch("/{user_id}/role")
def set_role(
    user_id: int,
    payload: RoleChangeIn,
    request: Request,
    ctx: AuthContext = Depends(require_permission("roles:manage")),
    db: Session = Depends(get_db),
) -> dict:
    target = change_user_role(
        db,
        actor=ctx.user,
        target_id=user_id,
        role_name=payload.role,
        ip=_client_ip(request),
    )
    return {"data": {"user": UserOut.from_user(target).model_dump(mode="json")}}
