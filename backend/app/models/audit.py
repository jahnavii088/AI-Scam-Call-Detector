from datetime import timedelta
from typing import Literal

from pydantic import AwareDatetime, Field

from .base import Document, Id, Model, now


class Metadata(Model):
    pass


class Audit(Document):
    user_id: Id | None
    action: Literal[
        "registration",
        "login",
        "audio_uploaded",
        "analysis_started",
        "analysis_completed",
        "analysis_failed",
        "report_downloaded",
        "recording_deleted",
        "report_deleted",
        "account_deleted",
        "password_changed",
        "google_linked",
        "logout",
    ]
    resource_type: Literal["user", "audio", "analysis", "report"] = "user"
    resource_id: Id | None = None
    status: Literal["success", "failure"] = "success"
    metadata: Metadata = Field(default_factory=Metadata)
    expires_at: AwareDatetime = Field(
        default_factory=lambda: now() + timedelta(days=30)
    )
