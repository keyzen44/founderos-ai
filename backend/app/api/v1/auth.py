"""Authentication endpoints: CSRF, register, login, logout, session, password reset."""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.core.cookies import CSRF_COOKIE_NAME, clear_session_cookie, set_csrf_cookie, set_session_cookie
from app.core.rate_limit import rate_limiter
from app.core.security import new_csrf_token
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context
from app.schemas.auth import LoginIn, PasswordResetIn, PasswordResetRequestIn, RegisterIn, UserOut
from app.services.auth.mailer import send_reset_email
from app.services.auth.service import (
    normalize_email,
    authenticate,
    confirm_password_reset,
    register_user,
    request_password_reset,
    sign_out,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> Optional[str]:
    # X-Forwarded-For is intentionally ignored until a trusted proxy is configured.
    return request.client.host if request.client else None


def _limit(request: Request, bucket: str) -> None:
    rate_limiter.hit(
        f"{bucket}:{_client_ip(request)}",
        settings.auth_rate_limit_attempts,
        settings.auth_rate_limit_window_seconds,
    )


@router.get("/csrf")
def csrf(request: Request, response: Response) -> dict:
    """Issue (or reuse) the CSRF token. The same value is sent back in X-CSRF-Token."""
    existing = request.cookies.get(CSRF_COOKIE_NAME)
    token = existing if existing and len(existing) >= 32 else new_csrf_token()
    set_csrf_cookie(response, token)
    return {"data": {"csrf_token": token}}


@router.post("/register", status_code=201)
def register(payload: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    _limit(request, "register")
    user, token = register_user(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        ip=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    set_session_cookie(response, token)
    return {"data": {"user": UserOut.from_user(user).model_dump(mode="json")}}


@router.post("/login")
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    _limit(request, "login")
    user, token = authenticate(
        db,
        email=payload.email,
        password=payload.password,
        ip=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    set_session_cookie(response, token)
    return {"data": {"user": UserOut.from_user(user).model_dump(mode="json")}}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    """Revoke the current session. Always succeeds so a stale browser can still clean up."""
    sign_out(db, request.cookies.get(settings.session_cookie_name), _client_ip(request))
    clear_session_cookie(response)
    return {"data": {"status": "signed_out"}}


@router.get("/me")
def me(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {
        "data": {
            "user": UserOut.from_user(ctx.user).model_dump(mode="json"),
            "permissions": sorted(ctx.permissions),
        }
    }


@router.post("/password-reset-request", status_code=202)
def password_reset_request(
    payload: PasswordResetRequestIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    _limit(request, "reset")
    token = request_password_reset(db, email=payload.email, ip=_client_ip(request))
    data: dict = {
        "message": "If an account exists for that email, password reset instructions have been prepared.",
        "delivery": "email" if settings.smtp_host else "not_configured",
    }
    if token and settings.smtp_host:
        # Sent after the response, so the reply takes the same time whether or not the account exists.
        background.add_task(send_reset_email, normalize_email(payload.email), token)
    if token and settings.auth_expose_reset_token:
        data["reset_token"] = token  # development/test only; blocked in production
    return {"data": data}


@router.post("/password-reset")
def password_reset(payload: PasswordResetIn, request: Request, db: Session = Depends(get_db)) -> dict:
    _limit(request, "reset")
    confirm_password_reset(db, raw_token=payload.token, new_password=payload.password, ip=_client_ip(request))
    return {"data": {"status": "password_updated"}}
