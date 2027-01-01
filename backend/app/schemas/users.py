"""Profile, settings and role-management schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.permissions import ROLE_EXECUTIVE_ASSISTANT, ROLE_FOUNDER, ROLE_TEAM_MEMBER
from app.schemas.auth import check_password_policy


class ProfileUpdateIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=120)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)

    @field_validator("new_password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password_policy(v)


class SettingsIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    timezone: str = Field(min_length=3, max_length=64)


class SettingsOut(BaseModel):
    timezone: str


class RoleChangeIn(BaseModel):
    role: Literal["FOUNDER", "EXECUTIVE_ASSISTANT", "TEAM_MEMBER"]


ASSIGNABLE_ROLES = (ROLE_FOUNDER, ROLE_EXECUTIVE_ASSISTANT, ROLE_TEAM_MEMBER)
