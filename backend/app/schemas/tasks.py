"""Request schemas for tasks, subtasks and comments."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["not_started", "in_progress", "waiting", "blocked", "completed", "cancelled"]
Priority = Literal["critical", "high", "medium", "low"]
Recurrence = Literal["none", "daily", "weekly", "monthly"]


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("This field cannot be blank.")
    return value.strip()


class TaskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    status: Status = "not_started"
    priority: Priority = "medium"
    assignee_id: Optional[int] = None
    due_at: Optional[str] = Field(default=None, max_length=32)
    recurrence: Recurrence = "none"

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return _not_blank(value)


class TaskPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    status: Optional[Status] = None
    priority: Optional[Priority] = None
    assignee_id: Optional[int] = None
    due_at: Optional[str] = Field(default=None, max_length=32)
    recurrence: Optional[Recurrence] = None


class SubtaskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return _not_blank(value)


class SubtaskPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_done: bool


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(min_length=1, max_length=4000)

    @field_validator("body")
    @classmethod
    def check_body(cls, value: str) -> str:
        return _not_blank(value)
