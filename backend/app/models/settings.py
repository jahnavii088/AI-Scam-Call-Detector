from typing import Literal

from pydantic import AwareDatetime, Field

from .base import Model, Owned, now


class Notifications(Model):
    analysis_completed: bool = True
    email_notifications: bool = False


class Settings(Owned):
    retain_audio: bool = False
    retain_reports: bool = True
    audio_retention_days: int = Field(0, ge=0, le=7)
    preferred_language: Literal["en", "hi", "te", "auto"] = "en"
    theme: Literal["light", "dark", "system"] = "light"
    notifications: Notifications = Field(default_factory=Notifications)
    updated_at: AwareDatetime = Field(default_factory=now)
