"""User-related Pydantic schemas.

Original MERN equivalent:
    - user.model.js's `toJSON` transform, which strips `password` and
      `__v` and leaves Mongo's `_id` in place.

`UserRead` reproduces that exact wire shape (including the `_id` key,
via a field alias) so the React frontend's assumptions about the user
object require zero changes.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


class UserRead(BaseModel):
    """Public-facing user representation. Never includes hashed_password.

    `id` is serialized as `_id` (alias) to match the original Mongoose
    JSON shape the frontend was built against.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID = Field(alias="_id")
    name: str
    email: EmailStr
    avatar: str
    role: UserRole
    created_at: datetime


class UserRegisterRequest(BaseModel):
    """Body for POST /api/auth/register. Field names match the original
    exactly (`name`, `email`, `password`) so no frontend payload changes
    are needed.
    """

    name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        """Original app had NO password strength validation at all —
        any non-empty string was accepted. This is a deliberate,
        additive hardening for a "production-ready" auth system, flagged
        here since it's stricter than the original and could reject
        passwords the old backend would have accepted.
        """
        if not any(c.isdigit() for c in value):
            raise ValueError("Password must contain at least one digit")
        if not any(c.isalpha() for c in value):
            raise ValueError("Password must contain at least one letter")
        return value


class UserLoginRequest(BaseModel):
    """Body for POST /api/auth/login."""

    email: EmailStr
    password: str = Field(min_length=1)
