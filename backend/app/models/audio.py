from typing import Literal

from pydantic import AwareDatetime, Field

from .base import Owned, now


class Audio(Owned):
    file_name: str = Field(min_length=1, max_length=240)
    storage_key: str = Field(
        pattern=r"^(audio/[0-9a-f]{24}/)?[0-9a-f]{24,32}\.(wav|mp3|m4a)$"
    )
    file_size_bytes: int = Field(gt=0)
    duration_seconds: float = Field(gt=0)
    mime_type: Literal["audio/mpeg", "audio/wav", "audio/mp4"]
    language: Literal["en", "hi", "te", "auto"] = "auto"
    description: str = Field("", max_length=300)
    consent_confirmed: Literal[True]
    consent_confirmed_at: AwareDatetime = Field(default_factory=now)
    upload_status: Literal["uploading", "completed", "deleting", "deleted"] = (
        "completed"
    )
    expires_at: AwareDatetime
    audio_deleted_at: AwareDatetime | None = None
    last_analysis_at: AwareDatetime | None = None
