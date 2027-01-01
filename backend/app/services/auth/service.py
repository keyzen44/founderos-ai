"""Authentication workflows: registration, sign-in, sessions, password reset and change."""

from datetime import timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.audit import record_audit
from app.core.errors import (
    AccountLockedError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    PermissionDenied,
    ServiceUnavailableError,
    ValidationError,
)
from app.core.permissions import ROLE_FOUNDER, ROLE_TEAM_MEMBER
from app.core.security import (
    burn_password_time,
    hash_password,
    hash_token,
    new_token,
    verify_password,
)
from app.core.time import as_utc, utcnow
from app.models import PasswordResetToken, Role, User, UserSession, UserSettings

DEFAULT_TIMEZONE = "Asia/Kolkata"
INVALID_CREDENTIALS_MESSAGE = "Email or password is incorrect."
SESSION_REQUIRED_MESSAGE = "Sign in to continue."
RESET_INVALID_MESSAGE = "This reset link is invalid or has expired. Request a new one."
_LAST_SEEN_WRITE_INTERVAL = timedelta(seconds=60)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _get_role(db: Session, name: str) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise ServiceUnavailableError(
            "Roles are not initialised. Run database migrations and restart the server."
        )
    return role


def _create_session(db: Session, user: User, ip: Optional[str], user_agent: Optional[str]) -> str:
    token = new_token()
    now = utcnow()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=now,
            last_seen_at=now,
            idle_expires_at=now + timedelta(minutes=settings.session_expire_minutes),
            absolute_expires_at=now + timedelta(hours=settings.session_absolute_hours),
            ip_address=(ip or "")[:64] or None,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    return token


def register_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    ip: Optional[str],
    user_agent: Optional[str],
) -> tuple[User, str]:
    """Create an account and sign it in.

    The first account ever created becomes FOUNDER so the system can be bootstrapped.
    Every later self-registration becomes TEAM_MEMBER; a founder assigns other roles.
    """
    email = normalize_email(email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ConflictError("An account with this email already exists.")

    is_first_account = (db.scalar(select(func.count(User.id))) or 0) == 0
    role = _get_role(db, ROLE_FOUNDER if is_first_account else ROLE_TEAM_MEMBER)
    now = utcnow()
    user = User(
        email=email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        password_changed_at=now,
        last_login_at=now,
    )
    user.settings = UserSettings(timezone=DEFAULT_TIMEZONE)
    db.add(user)
    try:
        db.flush()
        record_audit(
            db,
            action="auth.registered",
            actor_user_id=user.id,
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip,
            metadata={"role": role.name, "bootstrap": is_first_account},
        )
        token = _create_session(db, user, ip, user_agent)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("An account with this email already exists.")
    db.refresh(user)
    return user, token


def authenticate(
    db: Session,
    *,
    email: str,
    password: str,
    ip: Optional[str],
    user_agent: Optional[str],
) -> tuple[User, str]:
    """Verify credentials and open a session. Failures never reveal which part was wrong."""
    email = normalize_email(email)
    user = db.scalar(select(User).where(User.email == email))

    if user is None:
        burn_password_time(password)
        record_audit(db, action="auth.login_failed", ip_address=ip, metadata={"reason": "unknown_account"})
        db.commit()
        raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE, code="INVALID_CREDENTIALS")

    now = utcnow()
    locked_until = as_utc(user.locked_until)
    if locked_until is not None and locked_until > now:
        raise AccountLockedError(
            "Too many failed sign-in attempts. Wait a few minutes or reset your password."
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        reason = "bad_password"
        if user.failed_login_count >= settings.auth_max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.auth_lockout_minutes)
            user.failed_login_count = 0
            reason = "bad_password_locked"
        record_audit(db, action="auth.login_failed", actor_user_id=user.id, ip_address=ip, metadata={"reason": reason})
        db.commit()
        raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE, code="INVALID_CREDENTIALS")

    if not user.is_active:
        record_audit(db, action="auth.login_failed", actor_user_id=user.id, ip_address=ip, metadata={"reason": "inactive"})
        db.commit()
        raise PermissionDenied("This account is disabled. Ask a founder to restore access.", code="ACCOUNT_DISABLED")

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    token = _create_session(db, user, ip, user_agent)
    record_audit(db, action="auth.login_succeeded", actor_user_id=user.id, ip_address=ip)
    db.commit()
    db.refresh(user)
    return user, token


def resolve_session(db: Session, raw_token: Optional[str]) -> tuple[UserSession, User]:
    """Validate a session cookie value and slide its idle expiry."""
    if not raw_token:
        raise AuthenticationError(SESSION_REQUIRED_MESSAGE, code="NOT_AUTHENTICATED")

    session_row = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    if session_row is None or session_row.revoked_at is not None:
        raise AuthenticationError(SESSION_REQUIRED_MESSAGE, code="NOT_AUTHENTICATED")

    now = utcnow()
    absolute_expiry = as_utc(session_row.absolute_expires_at)
    idle_expiry = as_utc(session_row.idle_expires_at)
    if absolute_expiry <= now or idle_expiry <= now:
        session_row.revoked_at = now
        db.commit()
        raise AuthenticationError("Your session has expired. Sign in again to continue.", code="SESSION_EXPIRED")

    user = db.get(User, session_row.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError(SESSION_REQUIRED_MESSAGE, code="NOT_AUTHENTICATED")

    last_seen = as_utc(session_row.last_seen_at)
    if last_seen is None or now - last_seen > _LAST_SEEN_WRITE_INTERVAL:
        session_row.last_seen_at = now
        session_row.idle_expires_at = min(
            now + timedelta(minutes=settings.session_expire_minutes), absolute_expiry
        )
        db.commit()
    return session_row, user


def sign_out(db: Session, raw_token: Optional[str], ip: Optional[str]) -> None:
    """Revoke the session behind the cookie, if any. Idempotent."""
    if not raw_token:
        return
    session_row = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    if session_row is None or session_row.revoked_at is not None:
        return
    session_row.revoked_at = utcnow()
    record_audit(db, action="auth.logout", actor_user_id=session_row.user_id, ip_address=ip)
    db.commit()


def request_password_reset(db: Session, *, email: str, ip: Optional[str]) -> Optional[str]:
    """Create a single-use reset token for an existing active account.

    Returns the raw token only when the account exists. Callers must not reveal
    whether an account exists to the requester.
    """
    email = normalize_email(email)
    user = db.scalar(select(User).where(User.email == email))
    record_audit(
        db,
        action="auth.password_reset_requested",
        actor_user_id=user.id if user else None,
        ip_address=ip,
        metadata={"account_found": user is not None},
    )
    if user is None or not user.is_active:
        db.commit()
        return None

    now = utcnow()
    outstanding = db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
    )
    for old in outstanding:
        old.used_at = now  # invalidate earlier unused links

    token = new_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=now,
            expires_at=now + timedelta(minutes=settings.password_reset_minutes),
        )
    )
    db.commit()
    return token


def confirm_password_reset(db: Session, *, raw_token: str, new_password: str, ip: Optional[str]) -> None:
    now = utcnow()
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw_token)))
    if row is None or row.used_at is not None or as_utc(row.expires_at) <= now:
        raise BadRequestError(RESET_INVALID_MESSAGE, code="INVALID_RESET_TOKEN")

    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise BadRequestError(RESET_INVALID_MESSAGE, code="INVALID_RESET_TOKEN")

    user.password_hash = hash_password(new_password)
    user.password_changed_at = now
    user.failed_login_count = 0
    user.locked_until = None
    row.used_at = now
    # A reset means a possible compromise: end every active session.
    for session_row in db.scalars(
        select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
    ):
        session_row.revoked_at = now
    record_audit(db, action="auth.password_reset_completed", actor_user_id=user.id, ip_address=ip)
    db.commit()


def change_password(
    db: Session,
    *,
    user: User,
    current_session_id: int,
    current_password: str,
    new_password: str,
    ip: Optional[str],
) -> None:
    if not verify_password(current_password, user.password_hash):
        record_audit(db, action="auth.password_change_failed", actor_user_id=user.id, ip_address=ip)
        db.commit()
        raise BadRequestError("Your current password is incorrect.", code="INVALID_CURRENT_PASSWORD")
    if verify_password(new_password, user.password_hash):
        raise ValidationError("Choose a password that is different from your current one.")

    now = utcnow()
    user.password_hash = hash_password(new_password)
    user.password_changed_at = now
    # Keep the current browser signed in; end every other session.
    for session_row in db.scalars(
        select(UserSession).where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
            UserSession.id != current_session_id,
        )
    ):
        session_row.revoked_at = now
    record_audit(db, action="auth.password_changed", actor_user_id=user.id, ip_address=ip)
    db.commit()
