"""Background scheduler (APScheduler). Started from the app lifespan; tests switch it off."""

import datetime as dt
import logging
import uuid
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.time import utcnow
from app.database import SessionLocal
from app.models.automations import Automation, SchedulerLease
from app.services.automations.workflows import WORKFLOWS

log = logging.getLogger("founderos.automations")
_scheduler: Optional[BackgroundScheduler] = None


def _trigger(key: str, hour: Optional[int]) -> CronTrigger:
    w = WORKFLOWS[key]
    if w.schedule == "hourly":
        return CronTrigger(minute=5)
    if w.schedule == "weekly":
        return CronTrigger(day_of_week="mon", hour=hour if hour is not None else w.default_hour, minute=0)
    return CronTrigger(hour=hour if hour is not None else w.default_hour, minute=0)


# Each server process has its own scheduler. With several workers, every process fires the
# same cron time, so each job must be claimed before it runs. The claim is not released on
# success: it expires on its own, which stops a slower worker from repeating the same run.
LEASE_TTL = dt.timedelta(minutes=10)
PROCESS_ID = uuid.uuid4().hex


def acquire_lease(db: Session, name: str, holder: str, ttl: dt.timedelta = LEASE_TTL) -> bool:
    """Take the lease if it is free, expired, or already held by ``holder``. Returns True when we hold it."""
    now = utcnow().replace(tzinfo=None)
    expires = now + ttl
    claimed = db.execute(
        update(SchedulerLease)
        .where(SchedulerLease.name == name, or_(SchedulerLease.expires_at < now, SchedulerLease.holder == holder))
        .values(holder=holder, expires_at=expires)
    )
    if claimed.rowcount == 1:
        db.commit()
        return True
    db.rollback()
    try:
        db.add(SchedulerLease(name=name, holder=holder, expires_at=expires))
        db.commit()
        return True
    except IntegrityError:  # another process created the row first
        db.rollback()
        return False


def _job(key: str) -> None:
    from app.services.automations import service

    with SessionLocal() as db:
        if not acquire_lease(db, f"automation:{key}", PROCESS_ID):
            log.debug("workflow %s is claimed by another server process", key)
            return
        try:
            service.run_scheduled(db, key)
        except Exception:  # noqa: BLE001
            log.exception("scheduled run of %s crashed", key)


def start() -> None:
    global _scheduler
    if _scheduler is not None or not settings.automations_scheduler_enabled:
        return
    from app.services.automations import service

    with SessionLocal() as db:
        service.ensure_catalogue(db)
        rows = {a.key: a for a in db.query(Automation).all()}
    _scheduler = BackgroundScheduler(timezone="UTC")
    for key in WORKFLOWS:
        _scheduler.add_job(_job, _trigger(key, rows[key].hour if key in rows else None), args=[key], id=key, replace_existing=True, max_instances=1, coalesce=True)
    _scheduler.start()
    log.info("automation scheduler started with %d workflows", len(WORKFLOWS))


def reschedule(key: str) -> None:
    """Apply a changed time of day. Does nothing when the scheduler is not running."""
    if _scheduler is None:
        return
    with SessionLocal() as db:
        row = db.query(Automation).filter(Automation.key == key).one_or_none()
        hour = row.hour if row else None
    _scheduler.reschedule_job(key, trigger=_trigger(key, hour))


def stop() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
