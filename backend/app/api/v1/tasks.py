"""Task endpoints. Visibility is scoped per user; see services/tasks/service.py."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.work import TASK_STATUSES, TASK_PRIORITIES, TASK_VIEWS
from app.database import get_db
from app.dependencies import AuthContext, get_auth_context, require_permission
from app.schemas.tasks import CommentIn, SubtaskIn, SubtaskPatch, TaskIn, TaskPatch
from app.services.calendar.timeutil import zone
from app.services.tasks.service import (
    add_comment,
    add_subtask,
    create_task,
    delete_task,
    get_task,
    list_history,
    list_tasks,
    serialize_task,
    set_subtask_done,
    update_task,
)
from app.services.users.service import get_settings

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _tz(db: Session, ctx: AuthContext) -> str:
    return get_settings(db, ctx.user).timezone


@router.get("")
def list_all(
    view: str = Query("all", max_length=20),
    status: Optional[str] = Query(None, max_length=24),
    priority: Optional[str] = Query(None, max_length=16),
    q: Optional[str] = Query(None, max_length=120),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    if view not in TASK_VIEWS:
        raise ValidationError("Unknown task view.", details=[{"field": "view", "message": "Choose a listed view."}])
    if status is not None and status not in TASK_STATUSES:
        raise ValidationError("Unknown status.", details=[{"field": "status", "message": "Choose a listed status."}])
    if priority is not None and priority not in TASK_PRIORITIES:
        raise ValidationError("Unknown priority.", details=[{"field": "priority", "message": "Choose a listed priority."}])
    tz = _tz(db, ctx)
    tasks = list_tasks(db, ctx, tz, view=view, status=status, priority=priority, q=q)
    return {"data": {"items": [serialize_task(t, tz) for t in tasks], "view": view, "timezone": tz}}


@router.post("", status_code=201)
def create(
    payload: TaskIn,
    ctx: AuthContext = Depends(require_permission("tasks:manage")),
    db: Session = Depends(get_db),
) -> dict:
    tz = _tz(db, ctx)
    task = create_task(db, actor=ctx.user, data=payload, tz=tz)
    return {"data": {"task": serialize_task(get_task(db, ctx, task.id), tz, detail=True)}}


@router.get("/{task_id}")
def read(task_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    tz = _tz(db, ctx)
    return {"data": {"task": serialize_task(get_task(db, ctx, task_id), tz, detail=True)}}


@router.patch("/{task_id}")
def update(
    task_id: int,
    payload: TaskPatch,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    tz = _tz(db, ctx)
    task = get_task(db, ctx, task_id)
    updated, next_id = update_task(db, ctx=ctx, task=task, patch=payload.model_dump(exclude_unset=True), tz=tz)
    return {"data": {"task": serialize_task(updated, tz, detail=True), "next_task_id": next_id}}


@router.delete("/{task_id}")
def remove(
    task_id: int,
    ctx: AuthContext = Depends(require_permission("tasks:manage")),
    db: Session = Depends(get_db),
) -> dict:
    delete_task(db, actor=ctx.user, task=get_task(db, ctx, task_id))
    return {"data": {"status": "deleted"}}


@router.post("/{task_id}/subtasks", status_code=201)
def create_subtask(
    task_id: int,
    payload: SubtaskIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    task = get_task(db, ctx, task_id)
    add_subtask(db, ctx=ctx, task=task, data=payload)
    return {"data": {"task": serialize_task(get_task(db, ctx, task_id), _tz(db, ctx), detail=True)}}


@router.patch("/{task_id}/subtasks/{subtask_id}")
def toggle_subtask(
    task_id: int,
    subtask_id: int,
    payload: SubtaskPatch,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    task = get_task(db, ctx, task_id)
    set_subtask_done(db, ctx=ctx, task=task, subtask_id=subtask_id, is_done=payload.is_done)
    return {"data": {"task": serialize_task(get_task(db, ctx, task_id), _tz(db, ctx), detail=True)}}


@router.post("/{task_id}/comments", status_code=201)
def comment(
    task_id: int,
    payload: CommentIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict:
    task = get_task(db, ctx, task_id)
    add_comment(db, ctx=ctx, task=task, data=payload)
    return {"data": {"task": serialize_task(get_task(db, ctx, task_id), _tz(db, ctx), detail=True)}}


@router.get("/{task_id}/history")
def history(task_id: int, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    return {"data": {"items": list_history(db, get_task(db, ctx, task_id))}}
