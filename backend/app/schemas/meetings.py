"""Request schemas for meetings, action items and the agenda."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

MeetingStatus = Literal["scheduled", "held", "cancelled"]
Priority = Literal["critical", "high", "medium", "low"]


def _clean(value: str) -> str:
    return value.strip()


class MeetingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    status: MeetingStatus = "scheduled"
    starts_at: Optional[str] = Field(default=None, max_length=32)
    timezone: Optional[str] = Field(default=None, max_length=64)
    location: str = Field(default="", max_length=200)
    attendees: list[str] = Field(default_factory=list, max_length=50)
    calendar_event_id: Optional[int] = None
    stakeholder_ids: list[int] = Field(default_factory=list, max_length=100)
    agenda: str = Field(default="", max_length=20000)
    notes: str = Field(default="", max_length=50000)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        value = _clean(value)
        if not value:
            raise ValueError("Give the meeting a title.")
        return value

    @field_validator("attendees")
    @classmethod
    def check_attendees(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            item = item.strip()
            if not item:
                continue
            if len(item) > 254 or "@" not in item:
                raise ValueError("Attendees must be email addresses.")
            cleaned.append(item)
        return cleaned


class MeetingPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    status: Optional[MeetingStatus] = None
    starts_at: Optional[str] = Field(default=None, max_length=32)
    timezone: Optional[str] = Field(default=None, max_length=64)
    location: Optional[str] = Field(default=None, max_length=200)
    attendees: Optional[list[str]] = Field(default=None, max_length=50)
    calendar_event_id: Optional[int] = None
    stakeholder_ids: Optional[list[int]] = Field(default=None, max_length=100)
    agenda: Optional[str] = Field(default=None, max_length=20000)
    notes: Optional[str] = Field(default=None, max_length=50000)
    summary: Optional[str] = Field(default=None, max_length=20000)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = _clean(value)
        if not value:
            raise ValueError("Give the meeting a title.")
        return value

    @field_validator("attendees")
    @classmethod
    def check_attendees(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return None
        return MeetingIn.check_attendees(value)


class ActionItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    owner_id: Optional[int] = None
    due_at: Optional[str] = Field(default=None, max_length=32)
    priority: Priority = "medium"

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        value = _clean(value)
        if not value:
            raise ValueError("Describe the action.")
        return value


class ActionItemPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    owner_id: Optional[int] = None
    due_at: Optional[str] = Field(default=None, max_length=32)
    priority: Optional[Priority] = None
