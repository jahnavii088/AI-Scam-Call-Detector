from typing import Literal

from pydantic import AwareDatetime, Field

from .base import Id, Owned, Risk, Score

Status = Literal[
    "pending",
    "uploading",
    "preprocessing",
    "transcribing",
    "analyzing_content",
    "analyzing_acoustics",
    "calculating_risk",
    "generating_report",
    "completed",
    "failed",
    "cancelled",
]
STAGES = {
    "pending": "Queued",
    "uploading": "Uploading audio",
    "preprocessing": "Audio preprocessing",
    "transcribing": "Speech-to-text transcription",
    "analyzing_content": "Linguistic analysis",
    "analyzing_acoustics": "Acoustic feature extraction",
    "calculating_risk": "Risk assessment",
    "generating_report": "AI report generation",
    "completed": "Complete",
    "failed": "Failed",
    "cancelled": "Cancelled",
}


class Analysis(Owned):
    audio_id: Id
    status: Status = "pending"
    progress: Score = 0
    current_stage: Status = "pending"
    risk_score: Score | None = None
    risk_level: Risk | None = None
    scam_category: str | None = None
    linguistic_score: Score | None = None
    acoustic_score: Score | None = None
    model_version: str
    scoring_version: str = "rules-v1"
    processing_time_seconds: float | None = Field(None, ge=0)
    error_message: str | None = None
    completed_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
