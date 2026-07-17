"""Pydantic models for the users API.

`User` is the full row as stored. `UserCreate` is the request body for POST —
the server mints the id and timestamps. `UserUpdate` is the PATCH body: every
field optional, only the ones sent are changed.

Typing uses Optional[...] (not X | None) so the module imports cleanly on
Python 3.9 as well as the newer runtime on Databricks Apps. Email is a plain
str validated by a regex, which avoids the extra email-validator dependency
that pydantic's EmailStr pulls in.
"""

import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    email: str = Field(..., max_length=320)
    department: Optional[str] = Field(default=None, max_length=100)
    is_active: bool = True

    @field_validator("email")
    @classmethod
    def _valid_email(cls, v: str) -> str:
        if not _EMAIL_RE.match(v):
            raise ValueError("invalid email address")
        return v


class UserCreate(UserBase):
    """POST body. id, created_at, updated_at are server-assigned."""


class UserUpdate(BaseModel):
    """PATCH body. All optional — only provided fields are updated."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    email: Optional[str] = Field(default=None, max_length=320)
    department: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = None

    @field_validator("email")
    @classmethod
    def _valid_email(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not _EMAIL_RE.match(v):
            raise ValueError("invalid email address")
        return v


class User(UserBase):
    """Full stored row, returned by the API."""

    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
