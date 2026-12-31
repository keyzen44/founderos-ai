"""Profile, preferences and team-role management."""

from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.errors import BadRequestError, NotFoundError, ValidationError
from app.models import Role, User, UserSettings


def update_profile(db: Session, *, user: User, full_name: str) -> User:
    user.full_name = full_name.strip()
    db.commit()
    db.refresh(user)
    return user


def get_settings(db: Session, user: User) -> UserSettings:
    """Return the user's settings row, creating it with defaults if missing."""
    row = db.get(UserSettings, user.id)
    if row is None:
        row = UserSettings(user_id=user.id, timezone="Asia/Kolkata")
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _validate_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError(
            "Choose a valid IANA time zone, for example Asia/Kolkata.",
            details=[{"field": "timezone", "message": "Unknown time zone."}],
        )
    return name


def update_settings(db: Session, *, user: User, timezone_name: str) -> UserSettings:
    row = get_settings(db, user)
    row.timezone = _validate_timezone(timezone_name)
    db.commit()
    db.refresh(row)
    return row


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at, User.id)))


def change_user_role(
    db: Session,
    *,
    actor: User,
    target_id: int,
    role_name: str,
    ip: Optional[str],
) -> User:
    if actor.id == target_id:
        raise BadRequestError(
            "You cannot change your own role. Ask another founder to do it.",
            code="SELF_ROLE_CHANGE",
        )
    target = db.get(User, target_id)
    if target is None:
        raise NotFoundError("User not found.")
    role: Optional[Role] = db.scalar(select(Role).where(Role.name == role_name))
    if role is None:
        raise ValidationError("Unknown role.")
    previous = target.role.name
    if previous == role.name:
        return target

    target.role = role
    record_audit(
        db,
        action="user.role_changed",
        actor_user_id=actor.id,
        entity_type="user",
        entity_id=str(target.id),
        ip_address=ip,
        metadata={"from": previous, "to": role.name},
    )
    db.commit()
    db.refresh(target)
    return target



def assignable_users(db: Session) -> list[User]:
    """Active accounts only, ordered by name. Exposes no email or role-change rights."""
    return list(db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.full_name, User.id)))
