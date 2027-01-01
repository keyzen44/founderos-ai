"""Task management: visibility scoping, validation, recurrence, subtasks, comments and history."""

import datetime as dt
import json
from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.core.time import as_utc, utcnow
from app.core.work import OPEN_STATUSES, PRIORITY_RANK, TASK_PRIORITIES, TASK_STATUSES, TASK_VIEWS
from app.dependencies import AuthContext
from app.models import Task, TaskComment, TaskHistory, TaskSubtask, User
from app.schemas.tasks import CommentIn, SubtaskIn, TaskIn
from app.services.calendar.timeutil import UTC, local_day_bounds, local_naive, parse_local, step_local, to_local_wall, wall_to_utc

TASK_FIELDS = ("title", "description", "status", "priority", "assignee_id", "due_at", "recurrence")
READ_ALL = "tasks:read_all"
READ_ASSIGNED = "tasks:read_assigned"
MANAGE = "tasks:manage"
PROGRESS = "tasks:update_progress"


# --- scope and permission --------------------------------------------------

def _scope(ctx: AuthContext) -> list:
    """Row-level visibility. Founders and assistants see every task; others see their own."""
    base = [Task.deleted_at.is_(None)]
    if READ_ALL in ctx.permissions:
        return base
    if READ_ASSIGNED in ctx.permissions:
        return base + [Task.assignee_id == ctx.user.id]
    raise PermissionDenied("You do not have permission to view tasks.")


def can_manage(ctx: AuthContext) -> bool:
    return MANAGE in ctx.permissions


def can_progress(ctx: AuthContext, task: Task) -> bool:
    return can_manage(ctx) or (PROGRESS in ctx.permissions and task.assignee_id == ctx.user.id)


def get_task(db: Session, ctx: AuthContext, task_id: int) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, *_scope(ctx)))
    if task is None:
        raise NotFoundError("Task not found.")
    return task


# --- helpers ---------------------------------------------------------------

def _is_open(task: Task) -> bool:
    return task.status in OPEN_STATUSES


def _is_overdue(task: Task, now: dt.datetime) -> bool:
    return _is_open(task) and task.due_at is not None and as_utc(task.due_at) < now


def _check_assignee(db: Session, assignee_id: Optional[int]) -> Optional[int]:
    if assignee_id is None:
        return None
    user = db.get(User, assignee_id)
    if user is None or not user.is_active:
        raise ValidationError(
            "Choose an active team member.",
            details=[{"field": "assignee_id", "message": "Choose an active team member."}],
        )
    return user.id


def _parse_due(value: Optional[str], tz: str) -> Optional[dt.datetime]:
    if value is None or not value.strip():
        return None
    return parse_local(value, tz, "due_at")


def _plain(field: str, value: Any) -> Any:
    if isinstance(value, dt.datetime):
        return as_utc(value).isoformat()
    return value


def _same(old: Any, new: Any) -> bool:
    if isinstance(old, dt.datetime) or isinstance(new, dt.datetime):
        if old is None or new is None:
            return old is new
        return as_utc(old) == as_utc(new)
    return old == new


def _log(db: Session, task: Task, actor: User, action: str, changes: dict[str, Any]) -> None:
    db.add(
        TaskHistory(
            task_id=task.id,
            actor_user_id=actor.id,
            action=action,
            changes_json=json.dumps(changes, sort_keys=True, default=str),
        )
    )


# --- queries ---------------------------------------------------------------

def list_tasks(
    db: Session,
    ctx: AuthContext,
    tz: str,
    *,
    view: str = "all",
    status: Optional[str] = None,
    priority: Optional[str] = None,
    q: Optional[str] = None,
    now: Optional[dt.datetime] = None,
) -> list[Task]:
    if view not in TASK_VIEWS:
        raise ValidationError("Unknown task view.", details=[{"field": "view", "message": "Choose a listed view."}])
    now = now or utcnow()
    day_start, day_end = local_day_bounds(now, tz)
    stmt = select(Task).where(*_scope(ctx))

    if view == "my":
        stmt = stmt.where(Task.assignee_id == ctx.user.id)
    elif view == "team":
        stmt = stmt.where(Task.assignee_id.is_not(None), Task.assignee_id != ctx.user.id)
    elif view == "founder":
        stmt = stmt.where(Task.priority.in_(["critical", "high"]), Task.status.in_(OPEN_STATUSES))
    elif view == "today":
        stmt = stmt.where(Task.status.in_(OPEN_STATUSES), Task.due_at >= day_start, Task.due_at < day_end)
    elif view == "upcoming":
        stmt = stmt.where(
            Task.status.in_(OPEN_STATUSES), Task.due_at >= day_end, Task.due_at < day_end + dt.timedelta(days=7)
        )
    elif view == "overdue":
        stmt = stmt.where(Task.status.in_(OPEN_STATUSES), Task.due_at.is_not(None), Task.due_at < now)
    elif view == "completed":
        stmt = stmt.where(Task.status == "completed")

    if status:
        stmt = stmt.where(Task.status == status)
    if priority:
        stmt = stmt.where(Task.priority == priority)
    if q and q.strip():
        needle = f"%{q.strip()}%"
        stmt = stmt.where(or_(Task.title.ilike(needle), Task.description.ilike(needle)))

    tasks = list(db.scalars(stmt))
    tasks.sort(
        key=lambda t: (
            t.due_at is None,
            as_utc(t.due_at) if t.due_at else now,
            PRIORITY_RANK[t.priority],
            t.id,
        )
    )
    return tasks


def list_history(db: Session, task: Task) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(TaskHistory).where(TaskHistory.task_id == task.id).order_by(TaskHistory.created_at.desc(), TaskHistory.id.desc())
    )
    out = []
    for row in rows:
        actor = db.get(User, row.actor_user_id) if row.actor_user_id else None
        out.append(
            {
                "id": row.id,
                "action": row.action,
                "actor": {"id": actor.id, "full_name": actor.full_name} if actor else None,
                "changes": json.loads(row.changes_json or "{}"),
                "created_at": as_utc(row.created_at).isoformat(),
            }
        )
    return out


# --- serialisation ---------------------------------------------------------

def serialize_task(task: Task, tz: str, *, detail: bool = False, now: Optional[dt.datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    done = sum(1 for s in task.subtasks if s.is_done)
    item: dict[str, Any] = {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "recurrence": task.recurrence,
        "assignee": {"id": task.assignee.id, "full_name": task.assignee.full_name} if task.assignee else None,
        "created_by": task.created_by,
        "due_at": as_utc(task.due_at).isoformat() if task.due_at else None,
        "due_local": to_local_wall(task.due_at, tz) if task.due_at else None,
        "completed_at": as_utc(task.completed_at).isoformat() if task.completed_at else None,
        "is_overdue": _is_overdue(task, now),
        "subtasks": [{"id": s.id, "title": s.title, "is_done": s.is_done} for s in task.subtasks],
        "subtask_done": done,
        "subtask_total": len(task.subtasks),
        "updated_at": as_utc(task.updated_at).isoformat() if task.updated_at else None,
    }
    if detail:
        item["comments"] = [
            {
                "id": c.id,
                "body": c.body,
                "author": {"id": c.author.id, "full_name": c.author.full_name} if c.author else None,
                "created_at": as_utc(c.created_at).isoformat(),
            }
            for c in task.comments
        ]
    return item


# --- commands --------------------------------------------------------------

def create_task(db: Session, *, actor: User, data: TaskIn, tz: str) -> Task:
    task = Task(
        title=data.title,
        description=data.description,
        status=data.status,
        priority=data.priority,
        assignee_id=_check_assignee(db, data.assignee_id),
        created_by=actor.id,
        due_at=_parse_due(data.due_at, tz),
        recurrence=data.recurrence,
        completed_at=utcnow() if data.status == "completed" else None,
    )
    db.add(task)
    db.flush()
    _log(db, task, actor, "created", {})
    db.commit()
    db.refresh(task)
    return task


def update_task(db: Session, *, ctx: AuthContext, task: Task, patch: dict[str, Any], tz: str) -> tuple[Task, Optional[int]]:
    """Apply a partial update. Returns the task and the id of any next recurring instance."""
    if not can_manage(ctx):
        extra = sorted(set(patch) - {"status"})
        if extra:
            raise PermissionDenied(
                "Team members can only update the status of their own tasks.",
                details=[{"field": name, "message": "Not allowed for your role."} for name in extra],
            )
        if not can_progress(ctx, task):
            raise PermissionDenied("You can only update tasks assigned to you.")

    for required in ("title", "status", "priority", "recurrence"):
        if required in patch and patch[required] is None:
            raise ValidationError("This field cannot be empty.", details=[{"field": required, "message": "Required."}])
    if "status" in patch and patch["status"] not in TASK_STATUSES:
        raise ValidationError("Unknown status.", details=[{"field": "status", "message": "Choose a listed status."}])
    if "priority" in patch and patch["priority"] not in TASK_PRIORITIES:
        raise ValidationError("Unknown priority.", details=[{"field": "priority", "message": "Choose a listed priority."}])
    if "assignee_id" in patch:
        patch["assignee_id"] = _check_assignee(db, patch["assignee_id"])
    if "due_at" in patch:
        patch["due_at"] = _parse_due(patch["due_at"], tz)

    changes: dict[str, Any] = {}
    for field in TASK_FIELDS:
        if field not in patch:
            continue
        old, new = getattr(task, field), patch[field]
        if not _same(old, new):
            changes[field] = {"from": _plain(field, old), "to": _plain(field, new)}
            setattr(task, field, new)
    if not changes:
        return task, None

    if "status" in changes:
        task.completed_at = utcnow() if task.status == "completed" else None
    if "assignee_id" in changes:
        action = "assigned"
    elif set(changes) == {"status"}:
        action = "status_changed"
    else:
        action = "updated"
    _log(db, task, actor=ctx.user, action=action, changes=changes)

    next_id = None
    if "status" in changes and task.status == "completed" and task.recurrence != "none" and task.due_at is not None:
        next_id = _spawn_next(db, task, actor=ctx.user, tz=tz)
    db.commit()
    db.refresh(task)
    return task, next_id


def _spawn_next(db: Session, task: Task, *, actor: User, tz: str) -> int:
    """Create the next instance of a recurring task, due one step later."""
    local_due = local_naive(task.due_at, tz)
    next_due = wall_to_utc(step_local(local_due, task.recurrence, 1), tz)
    nxt = Task(
        title=task.title,
        description=task.description,
        status="not_started",
        priority=task.priority,
        assignee_id=task.assignee_id,
        created_by=task.created_by,
        due_at=next_due,
        recurrence=task.recurrence,
    )
    db.add(nxt)
    db.flush()
    for sub in task.subtasks:
        db.add(TaskSubtask(task_id=nxt.id, title=sub.title, is_done=False))
    _log(db, nxt, actor, "created", {"reason": "recurrence", "from_task_id": task.id})
    return nxt.id


def delete_task(db: Session, *, actor: User, task: Task) -> None:
    task.deleted_at = utcnow()
    _log(db, task, actor, "deleted", {})
    db.commit()


def add_subtask(db: Session, *, ctx: AuthContext, task: Task, data: SubtaskIn) -> None:
    if not can_progress(ctx, task):
        raise PermissionDenied("You can only change subtasks on tasks assigned to you.")
    sub = TaskSubtask(task_id=task.id, title=data.title)
    db.add(sub)
    db.flush()
    _log(db, task, ctx.user, "subtask_added", {"subtask": {"title": data.title}})
    db.commit()


def set_subtask_done(db: Session, *, ctx: AuthContext, task: Task, subtask_id: int, is_done: bool) -> None:
    if not can_progress(ctx, task):
        raise PermissionDenied("You can only change subtasks on tasks assigned to you.")
    sub = next((s for s in task.subtasks if s.id == subtask_id), None)
    if sub is None:
        raise NotFoundError("Subtask not found.")
    if sub.is_done == is_done:
        return
    changes = {"subtask": {"title": sub.title, "done": {"from": sub.is_done, "to": is_done}}}
    sub.is_done = is_done
    _log(db, task, ctx.user, "subtask_updated", changes)
    db.commit()


def add_comment(db: Session, *, ctx: AuthContext, task: Task, data: CommentIn) -> None:
    db.add(TaskComment(task_id=task.id, author_id=ctx.user.id, body=data.body))
    _log(db, task, ctx.user, "commented", {})
    db.commit()
