from typing import Literal

from pydantic import AwareDatetime, EmailStr, Field, field_validator

from .base import Document, now


class User(Document):
    full_name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password_hash: str = Field(pattern=r"^\$argon2")
    role: Literal["user", "admin"] = "user"
    is_active: bool = True
    deletion_pending: bool = False
    is_verified: bool = False
    updated_at: AwareDatetime = Field(default_factory=now)
    last_login: AwareDatetime | None = None
    google_subject: str | None = None
    version: int = 0

    @field_validator("email")
    @classmethod
    def normalize(cls, v):
        return v.strip().lower()
