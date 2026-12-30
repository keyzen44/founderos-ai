"""Request dependencies: authentication, permission checks and CSRF protection."""

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.core.cookies import CSRF_COOKIE_NAME
from app.core.errors import CsrfError, PermissionDenied
from app.core.security import constant_time_equal
from app.database import get_db
from app.models import User
from app.services.auth.service import resolve_session

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True)
class AuthContext:
    session_id: int
    user: User
    permissions: frozenset[str]


def get_auth_context(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    """Resolve the signed-in user from the session cookie. Raises 401 otherwise."""
    raw = request.cookies.get(settings.session_cookie_name)
    session_row, user = resolve_session(db, raw)
    permissions = frozenset(p.code for p in user.role.permissions)
    return AuthContext(session_id=session_row.id, user=user, permissions=permissions)


def get_current_user(ctx: AuthContext = Depends(get_auth_context)) -> User:
    return ctx.user


def require_permission(code: str):
    """Dependency factory: allow the request only if the user's role grants ``code``."""

    def dependency(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if code not in ctx.permissions:
            raise PermissionDenied(
                "You do not have permission to perform this action.",
                details=[{"permission": code}],
            )
        return ctx

    return dependency


def enforce_csrf(request: Request) -> None:
    """Double-submit check: the X-CSRF-Token header must match the CSRF cookie."""
    if request.method in SAFE_METHODS:
        return
    cookie = request.cookies.get(CSRF_COOKIE_NAME)
    header = request.headers.get("X-CSRF-Token")
    if not cookie or not header or not constant_time_equal(cookie, header):
        raise CsrfError("Security check failed. Refresh the page and try again.")
