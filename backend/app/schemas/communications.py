"""Request schemas for email drafts."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Kind = Literal["follow_up", "reminder", "invitation", "rescheduling", "escalation", "introduction", "thank_you", "decline", "status_update"]
Tone = Literal["formal", "friendly", "concise", "warm", "direct", "persuasive"]
Fields = dict[str, str]


def _check_fields(value: Optional[Fields]) -> Optional[Fields]:
    if value is None:
        return None
    for key, text in value.items():
        if len(key) > 40 or len(str(text)) > 500:
            raise ValueError("A detail is too long.")
    return value


class EmailIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Kind
    tone: Tone = "formal"
    fields: Fields = Field(default_factory=dict)
    recipient: str = Field(default="", max_length=254)

    @field_validator("fields")
    @classmethod
    def check_fields(cls, value: Fields) -> Fields:
        return _check_fields(value) or {}


class EmailPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: Optional[str] = Field(default=None, max_length=200)
    recipient: Optional[str] = Field(default=None, max_length=254)
    body: Optional[str] = Field(default=None, max_length=20000)
    tone: Optional[Tone] = None
    fields: Optional[Fields] = None

    @field_validator("fields")
    @classmethod
    def check_fields(cls, value: Optional[Fields]) -> Optional[Fields]:
        return _check_fields(value)


class ConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool
