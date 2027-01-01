"""Request schemas for projects, stakeholders, notes, communications and requests."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["investor", "customer", "partner", "supplier", "advisor", "team", "media", "other"]
Channel = Literal["email", "call", "meeting", "message", "other"]
Direction = Literal["incoming", "outgoing"]
RequestStatus = Literal["open", "awaiting_response", "responded", "closed"]
ProjectStatus = Literal["active", "paused", "closed"]


def _required(value: str, message: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(message)
    return value


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    status: ProjectStatus = "active"

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return _required(value, "Give the project a name.")


class ProjectPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[ProjectStatus] = None


class StakeholderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    organization: str = Field(default="", max_length=120)
    role_title: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=254)
    category: Category = "other"
    project_id: Optional[int] = None
    owner_id: Optional[int] = None

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return _required(value, "Give the stakeholder a name.")

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        value = value.strip()
        if value and ("@" not in value or " " in value):
            raise ValueError("Enter a valid email address.")
        return value


class StakeholderPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    organization: Optional[str] = Field(default=None, max_length=120)
    role_title: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=254)
    category: Optional[Category] = None
    project_id: Optional[int] = None
    owner_id: Optional[int] = None
    is_active: Optional[bool] = None

    @field_validator("email")
    @classmethod
    def check_email(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else StakeholderIn.check_email(value)


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=5000)

    @field_validator("body")
    @classmethod
    def check_body(cls, value: str) -> str:
        return _required(value, "Write a note before saving.")


class CommunicationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Channel = "email"
    summary: str = Field(min_length=1, max_length=2000)
    occurred_at: Optional[str] = Field(default=None, max_length=32)

    @field_validator("summary")
    @classmethod
    def check_summary(cls, value: str) -> str:
        return _required(value, "Describe the communication.")


class RequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    direction: Direction = "incoming"
    status: Optional[RequestStatus] = None
    due_at: Optional[str] = Field(default=None, max_length=32)
    assignee_id: Optional[int] = None

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return _required(value, "Describe the request.")


class RequestPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    status: Optional[RequestStatus] = None
    due_at: Optional[str] = Field(default=None, max_length=32)
    assignee_id: Optional[int] = None


class RespondIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response: str = Field(min_length=1, max_length=5000)

    @field_validator("response")
    @classmethod
    def check_response(cls, value: str) -> str:
        return _required(value, "Write your response before sending.")
