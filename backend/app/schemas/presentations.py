"""Request schemas for presentations and slides."""

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.work import DECK_THEMES, SLIDE_KINDS


class DeckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    subtitle: str = Field(default="", max_length=200)
    theme: str = Field(default="ink", max_length=16)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Give the presentation a title.")
        return value

    @field_validator("theme")
    @classmethod
    def known_theme(cls, value: str) -> str:
        if value not in DECK_THEMES:
            raise ValueError("Choose a listed theme.")
        return value


class DeckPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=200)
    subtitle: Optional[str] = Field(default=None, max_length=200)
    theme: Optional[str] = Field(default=None, max_length=16)


class SlideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(default="content", max_length=24)
    title: Optional[str] = Field(default=None, max_length=200)
    body: Optional[str] = Field(default=None, max_length=2000)
    bullets: Optional[list[str]] = None
    table: Optional[dict[str, Any]] = None
    chart: Optional[dict[str, Any]] = None

    @field_validator("kind")
    @classmethod
    def known_kind(cls, value: str) -> str:
        if value not in SLIDE_KINDS:
            raise ValueError("Choose a listed slide type.")
        return value


class SlidePatch(SlideIn):
    kind: Optional[str] = Field(default=None, max_length=24)  # type: ignore[assignment]

    @field_validator("kind")
    @classmethod
    def known_kind_or_none(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in SLIDE_KINDS:
            raise ValueError("Choose a listed slide type.")
        return value


class MoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    direction: str = Field(max_length=4)
