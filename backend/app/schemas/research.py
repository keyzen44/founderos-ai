"""Request schemas for the research assistant."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ResearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="", max_length=200)
    query: str = Field(default="", max_length=500)
    category: str = Field(default="general", max_length=24)
    depth: str = Field(default="standard", max_length=16)
    source_count: int = Field(default=5, ge=1, le=50)
    report_format: str = Field(default="report", max_length=16)


class ResearchPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=200)
    body: Optional[str] = Field(default=None, max_length=50000)
    category: Optional[str] = Field(default=None, max_length=24)


class SourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="", max_length=200)
    url: str = Field(max_length=2000)
    publisher: str = Field(default="", max_length=120)
    published_on: str = Field(default="", max_length=10)
    notes: str = Field(default="", max_length=500)


class SourcePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=200)
    url: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=500)
    verification: Optional[str] = Field(default=None, max_length=16)
