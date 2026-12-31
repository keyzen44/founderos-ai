"""In-app notifications. Creating one is open to the system; reading and marking are limited to the recipient."""

import datetime as dt
from typing import Any, Optional

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.dependencies import AuthContext
from app.models.notifications import Notification, NotificationPreference

PRIORITIES = ("low", "normal", "high", "urgent")
# Kinds a user can switch off. Other kinds (for example system notices) are always delivered.
PREFERENCE_KINDS: dict[str, str] = {
    "daily_briefing": "Daily briefing",
    "deadline": "Deadline reminders",
    "meeting_follow_up": "Meeting follow-up",
    "stakeholder_follow_up": "Stakeholder follow-up",
    "weekly_report": "Weekly report",
    "meeting_change": "Meeting change alerts",
}
MAX_LIST = 100


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def notify(
    db: Session,
    user_id: int,
    *,
    kind: str,
    title: str,
    body: str = "",
    link: Optional[str] = None,
    priority: str = "normal",
    dedupe_key: Optional[str] = None,
) -> Optional[Notification]:
    """Store one notification. Returns None when the same dedupe key already exists for this user."""
    if priority not in PRIORITIES:
        raise ValueError(f"priority must be one of {PRIORITIES}")
    if kind in PREFERENCE_KINDS and not is_enabled(db, user_id, kind):
        return None  # the user switched this kind off; nothing is stored
    row = Notification(
        user_id=user_id,
        kind=kind[:64],
        priority=priority,
        title=title.strip()[:200],
        body=body.strip()[:1000],
        link=(link or None) and link[:200],
        dedupe_key=dedupe_key[:120] if dedupe_key else None,
        created_at=_now(),
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        return None
    return row


def is_enabled(db: Session, user_id: int, kind: str) -> bool:
    row = db.get(NotificationPreference, (user_id, kind))
    return True if row is None else row.enabled


def preferences(db: Session, ctx: AuthContext) -> list[dict[str, Any]]:
    return [
        {"kind": kind, "label": label, "enabled": is_enabled(db, ctx.user.id, kind)}
        for kind, label in PREFERENCE_KINDS.items()
    ]


def set_preferences(db: Session, ctx: AuthContext, changes: dict[str, bool]) -> list[dict[str, Any]]:
    unknown = [k for k in changes if k not in PREFERENCE_KINDS]
    if unknown:
        raise ValidationError(f"Unknown notification kind: {unknown[0]}")
    for kind, enabled in changes.items():
        row = db.get(NotificationPreference, (ctx.user.id, kind))
        if row is None:
            db.add(NotificationPreference(user_id=ctx.user.id, kind=kind, enabled=enabled))
        else:
            row.enabled = enabled
    db.commit()
    return preferences(db, ctx)


def _rank(column):  # urgent first, then high, normal, low
    return case({p: i for i, p in enumerate(PRIORITIES)}, value=column)


def list_for(
    db: Session,
    ctx: AuthContext,
    unread_only: bool = False,
    limit: int = 50,
    min_priority: Optional[str] = None,
) -> list[Notification]:
    if min_priority is not None and min_priority not in PRIORITIES:
        raise ValidationError("Choose a valid priority.")
    stmt = select(Notification).where(Notification.user_id == ctx.user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    if min_priority is not None:
        stmt = stmt.where(_rank(Notification.priority) >= PRIORITIES.index(min_priority))
    stmt = stmt.order_by(_rank(Notification.priority).desc(), Notification.created_at.desc(), Notification.id.desc())
    stmt = stmt.limit(min(limit, MAX_LIST))
    return list(db.scalars(stmt))


def unread_count(db: Session, ctx: AuthContext) -> int:
    return int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == ctx.user.id, Notification.read_at.is_(None)
            )
        )
        or 0
    )


def _own(db: Session, ctx: AuthContext, notification_id: int) -> Notification:
    row = db.get(Notification, notification_id)
    # Another user's notification looks the same as a missing one.
    if row is None or row.user_id != ctx.user.id:
        raise NotFoundError("Notification not found.")
    return row


def mark_read(db: Session, ctx: AuthContext, notification_id: int) -> Notification:
    row = _own(db, ctx, notification_id)
    if row.read_at is None:
        row.read_at = _now()
        db.commit()
    return row


def mark_all_read(db: Session, ctx: AuthContext) -> int:
    rows = db.scalars(
        select(Notification).where(Notification.user_id == ctx.user.id, Notification.read_at.is_(None))
    ).all()
    now = _now()
    for row in rows:
        row.read_at = now
    db.commit()
    return len(rows)


def serialize(row: Notification) -> dict[str, Any]:
    return {
        "id": row.id,
        "kind": row.kind,
        "priority": row.priority,
        "title": row.title,
        "body": row.body,
        "link": row.link,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "read": row.read_at is not None,
    }
