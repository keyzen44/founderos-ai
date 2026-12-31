"""Background scheduler (APScheduler). Started from the app lifespan; tests switch it off."""

import logging
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.database import SessionLocal
from app.models.automations import Automation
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


def _job(key: str) -> None:
    from app.services.automations import service

    with SessionLocal() as db:
        try:
            service.run_scheduled(db, key)
        except Exception:  # noqa: BLE001
            log.exception("scheduled run of %s crashed", key)


def start() -> None:
    global _scheduler
    if _scheduler is not None or not settings.automations_scheduler_enabled:
        return
    from sqlalchemy.exc import OperationalError

    from app.services.automations import service

    try:
        with SessionLocal() as db:
            service.ensure_catalogue(db)
            rows = {a.key: a for a in db.query(Automation).all()}
    except OperationalError:
        log.warning("Automation tables are missing. Run `alembic upgrade head` and restart; scheduler not started.")
        return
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
