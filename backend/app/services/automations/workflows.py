"""Built-in workflows. Each one reads real records and creates notifications with a dedupe key,
so running it twice for the same period does not repeat a reminder. No model is used here."""

import datetime as dt
from dataclasses import dataclass
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import as_utc
from app.core.work import OPEN_STATUSES
from app.models import CalendarEvent, CalendarEventChange, Meeting, MeetingActionItem, User
from app.models.stakeholders import StakeholderRequest
from app.models.task import Task
from app.services.notifications.service import notify


@dataclass(frozen=True)
class Workflow:
    key: str
    label: str
    description: str
    schedule: str  # hourly | daily | weekly
    default_hour: int | None
    run: Callable[[Session, dt.datetime], int]


def _day(now: dt.datetime) -> str:
    return now.strftime("%Y-%m-%d")


def daily_briefing(db: Session, now: dt.datetime) -> int:
    created = 0
    users = db.scalars(select(User).where(User.is_active.is_(True))).all()
    for user in users:
        open_tasks = db.scalars(
            select(Task).where(Task.assignee_id == user.id, Task.deleted_at.is_(None), Task.status.in_(OPEN_STATUSES))
        ).all()
        if not open_tasks:
            continue
        overdue = [t for t in open_tasks if t.due_at and as_utc(t.due_at) < now]
        body = f"{len(open_tasks)} open task(s)" + (f", {len(overdue)} overdue." if overdue else ".")
        if notify(db, user.id, kind="daily_briefing", title="Your day at a glance", body=body, link="/app/dashboard",
                  dedupe_key=f"daily_briefing:{_day(now)}"):
            created += 1
    return created


def deadline_reminders(db: Session, now: dt.datetime) -> int:
    horizon = now + dt.timedelta(hours=24)
    tasks = db.scalars(
        select(Task).where(
            Task.assignee_id.is_not(None),
            Task.deleted_at.is_(None),
            Task.status.in_(OPEN_STATUSES),
            Task.due_at.is_not(None),
            Task.due_at >= now,
            Task.due_at <= horizon,
        )
    ).all()
    created = 0
    for task in tasks:
        due = as_utc(task.due_at)
        if notify(db, task.assignee_id, kind="deadline", title=f"Due soon: {task.title}",
                  body=f"Due {due.strftime('%d %b %H:%M')} UTC.", link="/app/tasks", priority="high",
                  dedupe_key=f"deadline:{task.id}:{due.strftime('%Y-%m-%d')}"):
            created += 1
    return created


def meeting_follow_up(db: Session, now: dt.datetime) -> int:
    rows = db.execute(
        select(Meeting, MeetingActionItem)
        .join(MeetingActionItem, MeetingActionItem.meeting_id == Meeting.id)
        .where(
            Meeting.deleted_at.is_(None),
            Meeting.created_by.is_not(None),
            Meeting.starts_at.is_not(None),
            Meeting.starts_at < now,
            MeetingActionItem.status == "approved",
            MeetingActionItem.task_id.is_(None),
        )
    ).all()
    counts: dict[int, tuple[Meeting, int]] = {}
    for meeting, _item in rows:
        m, n = counts.get(meeting.id, (meeting, 0))
        counts[meeting.id] = (m, n + 1)
    created = 0
    for meeting, n in counts.values():
        if notify(db, meeting.created_by, kind="meeting_follow_up", title=f"Follow up: {meeting.title}",
                  body=f"{n} approved action item(s) are not tasks yet.", link="/app/meetings",
                  dedupe_key=f"meeting_follow_up:{meeting.id}:{_day(now)}"):
            created += 1
    return created


def stakeholder_follow_up(db: Session, now: dt.datetime) -> int:
    requests = db.scalars(
        select(StakeholderRequest).where(StakeholderRequest.status == "open", StakeholderRequest.due_at.is_not(None), StakeholderRequest.due_at < now)
    ).all()
    created = 0
    for req in requests:
        recipient = req.assignee_id or req.created_by
        if recipient is None:
            continue
        if notify(db, recipient, kind="stakeholder_follow_up", title=f"Overdue request: {req.title}",
                  body="This stakeholder request is past its due date.", link="/app/stakeholders", priority="high",
                  dedupe_key=f"stakeholder_follow_up:{req.id}:{_day(now)}"):
            created += 1
    return created


def weekly_report(db: Session, now: dt.datetime) -> int:
    since = now - dt.timedelta(days=7)
    done = db.scalars(select(Task).where(Task.completed_at.is_not(None), Task.completed_at >= since, Task.deleted_at.is_(None))).all()
    year, week, _ = now.isocalendar()
    body = f"{len(done)} task(s) completed in the last 7 days. Open the reports page for the detail."
    created = 0
    for user in db.scalars(select(User).where(User.is_active.is_(True))).all():
        if "reports:read" not in {p.code for p in user.role.permissions}:
            continue
        if notify(db, user.id, kind="weekly_report", title="Weekly report is ready", body=body, link="/app/reports",
                  dedupe_key=f"weekly_report:{year}-W{week:02d}"):
            created += 1
    return created


def meeting_change_alerts(db: Session, now: dt.datetime) -> int:
    since = now - dt.timedelta(hours=1)
    rows = db.execute(
        select(CalendarEventChange, Meeting, CalendarEvent)
        .join(CalendarEvent, CalendarEvent.id == CalendarEventChange.event_id)
        .join(Meeting, Meeting.calendar_event_id == CalendarEvent.id)
        .where(CalendarEventChange.created_at >= since, Meeting.deleted_at.is_(None), Meeting.created_by.is_not(None))
    ).all()
    created = 0
    for change, meeting, _event in rows:
        if change.actor_user_id == meeting.created_by:
            continue  # the owner made the change; no need to tell them
        if notify(db, meeting.created_by, kind="meeting_change", title=f"Meeting changed: {meeting.title}",
                  body=f"Calendar change: {change.action}.", link="/app/meetings", priority="high",
                  dedupe_key=f"meeting_change:{change.id}"):
            created += 1
    return created


WORKFLOWS: dict[str, Workflow] = {
    w.key: w
    for w in [
        Workflow("daily_briefing", "Daily founder briefing", "A short morning note with your open and overdue tasks.", "daily", 7, daily_briefing),
        Workflow("deadline_reminders", "Deadline reminders", "Tells you about tasks due in the next 24 hours.", "hourly", None, deadline_reminders),
        Workflow("meeting_follow_up", "Meeting follow-up", "Reminds the meeting owner about approved action items that are not tasks yet.", "daily", 9, meeting_follow_up),
        Workflow("stakeholder_follow_up", "Stakeholder follow-up", "Flags open stakeholder requests past their due date.", "daily", 9, stakeholder_follow_up),
        Workflow("weekly_report", "Weekly report", "Tells report readers each week that the report is ready.", "weekly", 8, weekly_report),
        Workflow("meeting_change_alerts", "Meeting change alerts", "Tells meeting owners when someone else changes their calendar event.", "hourly", None, meeting_change_alerts),
    ]
}
