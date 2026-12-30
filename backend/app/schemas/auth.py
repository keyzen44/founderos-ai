"""Auth request and response schemas.

Password policy: at least 12 characters and at most 72 bytes. bcrypt ignores
input beyond 72 bytes, so longer passwords are rejected rather than truncated.
"""

import datetime as dt
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer, field_validator

from app.core.time import as_utc
from app.models.user import User

PASSWORD_MIN_CHARS = 12
PASSWORD_MAX_BYTES = 72


def check_password_policy(value: str) -> str:
    if len(value) < PASSWORD_MIN_CHARS:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_CHARS} characters.")
    if len(value.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise ValueError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes.")
    if not value.strip():
        raise ValueError("Password cannot be only whitespace.")
    return value


class RegisterIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password_policy(v)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class PasswordResetRequestIn(BaseModel):
    email: EmailStr


class PasswordResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password_policy(v)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: Optional[dt.datetime]
    last_login_at: Optional[dt.datetime]

    @field_serializer("created_at", "last_login_at")
    def _utc(self, value: Optional[dt.datetime]) -> Optional[str]:
        # Stored values are UTC; emit an explicit offset so clients never guess.
        normalised = as_utc(value)
        return normalised.isoformat() if normalised else None

    @classmethod
    def from_user(cls, user: User) -> "UserOut":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.name,
            is_active=user.is_active,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
        )
