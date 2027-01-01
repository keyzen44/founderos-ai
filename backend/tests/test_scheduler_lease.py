"""Only one server process runs a scheduled workflow, even when every worker fires the same cron time."""

import datetime as dt

from app.database import SessionLocal
from app.models.automations import SchedulerLease
from app.services.automations import scheduler


def _acquire(name, holder):
    with SessionLocal() as db:
        return scheduler.acquire_lease(db, name, holder)


def test_second_process_is_refused_while_the_lease_is_live():
    assert _acquire("automation:daily_briefing", "worker-a") is True
    assert _acquire("automation:daily_briefing", "worker-b") is False


def test_holder_can_renew_its_own_lease():
    assert _acquire("automation:daily_briefing", "worker-a") is True
    assert _acquire("automation:daily_briefing", "worker-a") is True


def test_lease_can_be_taken_after_it_expires():
    assert _acquire("automation:daily_briefing", "worker-a") is True
    with SessionLocal() as db:
        row = db.get(SchedulerLease, "automation:daily_briefing")
        row.expires_at = dt.datetime(2000, 1, 1)  # long expired
        db.commit()
    assert _acquire("automation:daily_briefing", "worker-b") is True


def test_different_jobs_do_not_block_each_other():
    assert _acquire("automation:daily_briefing", "worker-a") is True
    assert _acquire("automation:weekly_report", "worker-b") is True


def test_a_job_runs_once_when_two_processes_fire_it(monkeypatch):
    from app.services.automations import service

    runs = []
    monkeypatch.setattr(service, "run_scheduled", lambda db, key: runs.append((key, scheduler.PROCESS_ID)))

    monkeypatch.setattr(scheduler, "PROCESS_ID", "worker-a")
    scheduler._job("daily_briefing")
    monkeypatch.setattr(scheduler, "PROCESS_ID", "worker-b")
    scheduler._job("daily_briefing")  # fires a moment later on the other worker

    assert runs == [("daily_briefing", "worker-a")]
