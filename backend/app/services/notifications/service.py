"""In-app notifications. Creating one is open to the system; reading and marking are limited to the recipient."""

import datetime as dt
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.dependencies import AuthContext
from app.models.notifications import Notification

PRIORITIES = ("low", "normal", "high", "urgent")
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


def list_for(db: Session, ctx: AuthContext, unread_only: bool = False, limit: int = 50) -> list[Notification]:
    stmt = select(Notification).where(Notification.user_id == ctx.user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(min(limit, MAX_LIST))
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
