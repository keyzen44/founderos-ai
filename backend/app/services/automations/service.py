"""Workflow settings, run history, manual runs, retries and duplicate prevention."""

import datetime as dt
import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.dependencies import AuthContext
from app.models.automations import Automation, AutomationRun
from app.services.automations.workflows import WORKFLOWS

log = logging.getLogger("founderos.automations")
READ = "automations:read"
MANAGE = "automations:manage"
STALE_AFTER = dt.timedelta(minutes=30)  # a run still "running" after this is treated as crashed
TRIGGERS = ("schedule", "manual", "retry")


def ensure_catalogue(db: Session) -> None:
    """Create a settings row for every built-in workflow that does not have one yet."""
    existing = {a.key for a in db.scalars(select(Automation)).all()}
    for w in WORKFLOWS.values():
        if w.key not in existing:
            db.add(Automation(key=w.key, enabled=True, hour=w.default_hour))
    db.commit()


def _require(ctx: AuthContext, permission: str) -> None:
    if permission not in ctx.permissions:
        raise PermissionDenied("You do not have permission to view or change automations.")


def _row(db: Session, key: str) -> Automation:
    if key not in WORKFLOWS:
        raise NotFoundError("Workflow not found.")
    row = db.scalar(select(Automation).where(Automation.key == key))
    if row is None:  # the scheduler may be off; the settings row is still needed
        ensure_catalogue(db)
        row = db.scalar(select(Automation).where(Automation.key == key))
    return row


def list_all(db: Session, ctx: AuthContext) -> list[dict[str, Any]]:
    _require(ctx, READ)
    ensure_catalogue(db)
    out = []
    for row in db.scalars(select(Automation).order_by(Automation.id)).all():
        w = WORKFLOWS[row.key]
        last = db.scalar(select(AutomationRun).where(AutomationRun.automation_id == row.id).order_by(AutomationRun.id.desc()).limit(1))
        out.append(serialize(row, w, last))
    return out


def update(db: Session, ctx: AuthContext, key: str, enabled: Optional[bool], hour: Optional[int]) -> dict[str, Any]:
    _require(ctx, MANAGE)
    row = _row(db, key)
    w = WORKFLOWS[key]
    if enabled is not None:
        row.enabled = enabled
    if hour is not None:
        if w.schedule == "hourly":
            raise ValidationError("This workflow runs every hour, so it has no start time.")
        if not 0 <= hour <= 23:
            raise ValidationError("Hour must be between 0 and 23 (UTC).")
        row.hour = hour
    record_audit(db, action="automation.updated", actor_user_id=ctx.user.id, entity_type="automation", entity_id=key,
                 metadata={"enabled": row.enabled, "hour": row.hour})
    db.commit()
    from app.services.automations import scheduler  # local import: the scheduler imports this module

    scheduler.reschedule(key)
    return serialize(row, w, None)


def _recover_stale(db: Session, row: Automation, now: dt.datetime) -> None:
    for stuck in db.scalars(select(AutomationRun).where(AutomationRun.automation_id == row.id, AutomationRun.status == "running")).all():
        if as_utc(stuck.started_at) < now - STALE_AFTER:
            stuck.status = "failed"
            stuck.finished_at = now
            stuck.error = "The run did not finish (the server stopped during it)."


def _execute(db: Session, row: Automation, trigger: str, retry_of: Optional[int] = None) -> AutomationRun:
    now = utcnow()
    _recover_stale(db, row, now)
    db.flush()  # make the recovery visible to the conflict check below
    if db.scalar(select(AutomationRun.id).where(AutomationRun.automation_id == row.id, AutomationRun.status == "running")):
        db.commit()
        raise ConflictError("This workflow is already running.")
    run = AutomationRun(automation_id=row.id, trigger=trigger, status="running", started_at=now, retry_of_id=retry_of)
    db.add(run)
    db.commit()
    try:
        created = WORKFLOWS[row.key].run(db, now)
        db.commit()
        run.status, run.created_count = "succeeded", created
    except Exception:  # noqa: BLE001 - a failed workflow must be recorded, not crash the scheduler
        db.rollback()
        log.exception("workflow %s failed", row.key)
        run = db.get(AutomationRun, run.id)
        run.status = "failed"
        run.error = "The workflow failed. The details are in the server log."
    run.finished_at = utcnow()
    row.last_run_at = run.finished_at
    db.commit()
    return run


def run_now(db: Session, ctx: AuthContext, key: str) -> AutomationRun:
    _require(ctx, MANAGE)
    row = _row(db, key)
    if not row.enabled:
        raise ConflictError("Turn this workflow on before running it.")
    run = _execute(db, row, "manual")
    record_audit(db, action="automation.run", actor_user_id=ctx.user.id, entity_type="automation", entity_id=key,
                 metadata={"run": run.id, "status": run.status})
    db.commit()
    return run


def run_scheduled(db: Session, key: str) -> Optional[AutomationRun]:
    """Called by the scheduler. Disabled workflows and overlapping runs are skipped quietly."""
    row = db.scalar(select(Automation).where(Automation.key == key))
    if row is None or not row.enabled:
        return None
    try:
        return _execute(db, row, "schedule")
    except ConflictError:
        return None


def retry(db: Session, ctx: AuthContext, run_id: int) -> AutomationRun:
    _require(ctx, MANAGE)
    old = db.get(AutomationRun, run_id)
    if old is None:
        raise NotFoundError("Run not found.")
    if old.status != "failed":
        raise ConflictError("Only a failed run can be retried.")
    row = db.get(Automation, old.automation_id)
    if not row.enabled:
        raise ConflictError("Turn this workflow on before retrying it.")
    run = _execute(db, row, "retry", retry_of=old.id)
    record_audit(db, action="automation.retry", actor_user_id=ctx.user.id, entity_type="automation", entity_id=row.key,
                 metadata={"from_run": old.id, "run": run.id, "status": run.status})
    db.commit()
    return run


def executions(db: Session, ctx: AuthContext, key: str, limit: int = 50) -> list[dict[str, Any]]:
    _require(ctx, READ)
    row = _row(db, key)
    rows = db.scalars(select(AutomationRun).where(AutomationRun.automation_id == row.id).order_by(AutomationRun.id.desc()).limit(min(limit, 100))).all()
    return [serialize_run(r) for r in rows]


def serialize(row: Automation, w, last: Optional[AutomationRun]) -> dict[str, Any]:
    return {
        "key": row.key,
        "label": w.label,
        "description": w.description,
        "schedule": w.schedule,
        "hour_utc": row.hour,
        "enabled": row.enabled,
        "last_run": serialize_run(last) if last else None,
    }


def serialize_run(r: AutomationRun) -> dict[str, Any]:
    return {
        "id": r.id,
        "trigger": r.trigger,
        "status": r.status,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "created_count": r.created_count,
        "error": r.error,
        "retry_of_id": r.retry_of_id,
    }
