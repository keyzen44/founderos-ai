"""Request schemas for trackers."""

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.trackers.templates import TEMPLATES


class TrackerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    template_key: str = Field(max_length=32)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Give the tracker a name.")
        return value

    @field_validator("template_key")
    @classmethod
    def known_template(cls, value: str) -> str:
        if value not in TEMPLATES:
            raise ValueError("Choose a listed template.")
        return value


class TrackerRename(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Give the tracker a name.")
        return value


class RowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    values: dict[str, Optional[Any]] = Field(default_factory=dict)


class RowPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    values: dict[str, Optional[Any]] = Field(default_factory=dict)
