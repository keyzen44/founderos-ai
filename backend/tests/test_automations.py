import dataclasses
import datetime as dt

from app.database import SessionLocal
from app.models.automations import AutomationRun
from app.models.task import Task
from app.models.user import User
from app.services.automations import workflows
from tests.helpers import get, new_client, patch, post, register


def _founder_and_team():
    founder = new_client()
    register(founder, "founder@example.com")
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    return founder, member, member_id


def _user_id(email):
    with SessionLocal() as db:
        return db.query(User).filter(User.email == email).one().id


def _task(assignee_id, hours_from_now, title="Send pricing sheet"):
    with SessionLocal() as db:
        db.add(Task(title=title, assignee_id=assignee_id, due_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=hours_from_now)))
        db.commit()


def test_all_six_workflows_are_listed_for_the_founder(client):
    founder, _, _ = _founder_and_team()
    items = get(founder, "/automations").json()["data"]["items"]
    assert {i["key"] for i in items} == {
        "daily_briefing", "deadline_reminders", "meeting_follow_up", "stakeholder_follow_up", "weekly_report", "meeting_change_alerts",
    }
    assert all(i["enabled"] for i in items)


def test_team_members_cannot_see_or_run_workflows(client):
    _, member, _ = _founder_and_team()
    assert get(member, "/automations").status_code == 403
    assert post(member, "/automations/deadline_reminders/run").status_code == 403


def test_manual_run_creates_deadline_reminder_once(client):
    founder, _, _ = _founder_and_team()
    _task(_user_id("founder@example.com"), hours_from_now=3)
    first = post(founder, "/automations/deadline_reminders/run").json()["data"]["execution"]
    assert first["status"] == "succeeded" and first["created_count"] == 1 and first["trigger"] == "manual"
    second = post(founder, "/automations/deadline_reminders/run").json()["data"]["execution"]
    assert second["status"] == "succeeded" and second["created_count"] == 0, "duplicate prevention"
    notes = get(founder, "/notifications").json()["data"]["items"]
    assert [n["title"] for n in notes] == ["Due soon: Send pricing sheet"]
    assert notes[0]["priority"] == "high"


def test_tasks_due_later_than_a_day_are_not_reminded(client):
    founder, _, _ = _founder_and_team()
    _task(_user_id("founder@example.com"), hours_from_now=72)
    assert post(founder, "/automations/deadline_reminders/run").json()["data"]["execution"]["created_count"] == 0


def test_disabled_workflow_does_not_run_until_turned_on(client):
    founder, _, _ = _founder_and_team()
    r = patch(founder, "/automations/deadline_reminders", {"enabled": False})
    assert r.json()["data"]["automation"]["enabled"] is False
    assert post(founder, "/automations/deadline_reminders/run").status_code == 409
    patch(founder, "/automations/deadline_reminders", {"enabled": True})
    assert post(founder, "/automations/deadline_reminders/run").status_code == 201


def test_hour_can_be_set_for_daily_but_not_hourly_workflows(client):
    founder, _, _ = _founder_and_team()
    r = patch(founder, "/automations/daily_briefing", {"hour_utc": 6})
    assert r.json()["data"]["automation"]["hour_utc"] == 6
    assert patch(founder, "/automations/deadline_reminders", {"hour_utc": 6}).status_code == 422
    assert patch(founder, "/automations/daily_briefing", {"hour_utc": 24}).status_code == 422


def test_failed_run_is_recorded_without_details_and_can_be_retried(client, monkeypatch):
    founder, _, _ = _founder_and_team()
    original = workflows.WORKFLOWS["daily_briefing"]

    def boom(db, now):
        raise RuntimeError("secret database detail")

    monkeypatch.setitem(workflows.WORKFLOWS, "daily_briefing", dataclasses.replace(original, run=boom))
    failed = post(founder, "/automations/daily_briefing/run").json()["data"]["execution"]
    assert failed["status"] == "failed"
    assert "secret" not in failed["error"] and "server log" in failed["error"]

    monkeypatch.setitem(workflows.WORKFLOWS, "daily_briefing", original)
    retried = post(founder, f"/automations/executions/{failed['id']}/retry").json()["data"]["execution"]
    assert retried["status"] == "succeeded" and retried["retry_of_id"] == failed["id"] and retried["trigger"] == "retry"

    history = get(founder, "/automations/daily_briefing/executions").json()["data"]["items"]
    assert [h["status"] for h in history] == ["succeeded", "failed"]


def test_only_failed_runs_can_be_retried(client):
    founder, _, _ = _founder_and_team()
    ok = post(founder, "/automations/weekly_report/run").json()["data"]["execution"]
    assert post(founder, f"/automations/executions/{ok['id']}/retry").status_code == 409


def test_overlapping_run_is_refused_and_a_crashed_run_is_recovered(client):
    founder, _, _ = _founder_and_team()
    post(founder, "/automations/weekly_report/run")
    with SessionLocal() as db:
        from app.models.automations import Automation

        auto = db.query(Automation).filter(Automation.key == "deadline_reminders").one()
        now = dt.datetime.now(dt.timezone.utc)
        db.add(AutomationRun(automation_id=auto.id, trigger="schedule", status="running", started_at=now))
        db.commit()
    assert post(founder, "/automations/deadline_reminders/run").status_code == 409

    with SessionLocal() as db:
        from app.models.automations import Automation

        auto = db.query(Automation).filter(Automation.key == "deadline_reminders").one()
        stuck = db.query(AutomationRun).filter(AutomationRun.automation_id == auto.id).one()
        stuck.started_at = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=2)
        db.commit()
    assert post(founder, "/automations/deadline_reminders/run").status_code == 201
    with SessionLocal() as db:
        stuck = db.query(AutomationRun).filter(AutomationRun.status == "failed").one()
        assert "did not finish" in stuck.error


def test_weekly_report_and_briefing_send_one_note_per_user_per_period(client):
    founder, _, _ = _founder_and_team()
    _task(_user_id("founder@example.com"), hours_from_now=5, title="Open thing")
    post(founder, "/automations/daily_briefing/run")
    post(founder, "/automations/daily_briefing/run")
    titles = [n["title"] for n in get(founder, "/notifications").json()["data"]["items"]]
    assert titles.count("Your day at a glance") == 1
    assert post(founder, "/automations/weekly_report/run").json()["data"]["execution"]["created_count"] == 1
    assert post(founder, "/automations/weekly_report/run").json()["data"]["execution"]["created_count"] == 0


def test_scheduler_is_off_in_tests_and_scheduled_runs_skip_disabled(client):
    from app.services.automations import scheduler, service

    assert scheduler._scheduler is None
    with SessionLocal() as db:
        service.ensure_catalogue(db)
        assert service.run_scheduled(db, "deadline_reminders") is not None
        from app.models.automations import Automation

        db.query(Automation).filter(Automation.key == "deadline_reminders").one().enabled = False
        db.commit()
        assert service.run_scheduled(db, "deadline_reminders") is None
