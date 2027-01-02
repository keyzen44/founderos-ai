"""Request schemas for documents."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

DocType = Literal["memo", "letter", "proposal", "board_update", "meeting_minutes", "policy", "statement_of_work", "report", "one_pager"]
Visibility = Literal["private", "team"]


class DocumentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    doc_type: DocType = "memo"
    visibility: Visibility = "private"
    content: str = Field(default="", max_length=200000)
    use_template: bool = False
    fields: dict[str, str] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Give the document a title.")
        return value


class DocumentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    content: Optional[str] = Field(default=None, max_length=200000)
    visibility: Optional[Visibility] = None
    note: str = Field(default="", max_length=200)


class DocumentAssistIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(default="", max_length=1000)

