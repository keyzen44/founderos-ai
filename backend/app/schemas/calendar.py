"""Request schemas for calendar events."""

import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Recurrence = Literal["none", "daily", "weekly", "monthly"]


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("This field cannot be blank.")
    return value.strip()


def _check_reminders(values: list[int]) -> list[int]:
    for minutes in values:
        if minutes < 0 or minutes > 10080:
            raise ValueError("Reminders must be between 0 and 10080 minutes before the event.")
    return sorted(set(values))


def _check_link(value: str) -> str:
    value = value.strip()
    if value and not value.startswith(("http://", "https://")):
        raise ValueError("Meeting links must start with http:// or https://.")
    return value


class EventIn(BaseModel):
    """A complete event. ``starts_at``/``ends_at`` are wall-clock times in ``timezone``."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    timezone: str = Field(min_length=1, max_length=64)
    starts_at: str = Field(min_length=1, max_length=32)
    ends_at: str = Field(min_length=1, max_length=32)
    location: str = Field(default="", max_length=200)
    meeting_link: str = Field(default="", max_length=500)
    attendees: list[EmailStr] = Field(default_factory=list, max_length=50)
    reminders_minutes: list[int] = Field(default_factory=list, max_length=10)
    recurrence: Recurrence = "none"
    recurrence_until: Optional[dt.date] = None
    check_conflicts: bool = True
    confirm_conflicts: bool = False

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return _not_blank(value)

    @field_validator("reminders_minutes")
    @classmethod
    def check_reminders(cls, value: list[int]) -> list[int]:
        return _check_reminders(value)

    @field_validator("meeting_link")
    @classmethod
    def check_link(cls, value: str) -> str:
        return _check_link(value)


class EventPatch(BaseModel):
    """Partial update. Only fields that are present are changed."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    timezone: Optional[str] = Field(default=None, min_length=1, max_length=64)
    starts_at: Optional[str] = Field(default=None, min_length=1, max_length=32)
    ends_at: Optional[str] = Field(default=None, min_length=1, max_length=32)
    location: Optional[str] = Field(default=None, max_length=200)
    meeting_link: Optional[str] = Field(default=None, max_length=500)
    attendees: Optional[list[EmailStr]] = Field(default=None, max_length=50)
    reminders_minutes: Optional[list[int]] = Field(default=None, max_length=10)
    recurrence: Optional[Recurrence] = None
    recurrence_until: Optional[dt.date] = None
    check_conflicts: Optional[bool] = None
    confirm_conflicts: Optional[bool] = None

    @field_validator("reminders_minutes")
    @classmethod
    def check_reminders(cls, value: Optional[list[int]]) -> Optional[list[int]]:
        return None if value is None else _check_reminders(value)

    @field_validator("meeting_link")
    @classmethod
    def check_link(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else _check_link(value)
