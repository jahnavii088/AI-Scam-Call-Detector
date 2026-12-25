from typing import Literal

from pydantic import Field

from .base import Confidence, Result, Score


class Indicator(Result):
    segment_id: str
    indicator_type: str
    category: str
    suspicious_phrase: str = Field(min_length=1)
    start_time: float = Field(ge=0)
    end_time: float = Field(ge=0)
    severity: Literal["low", "moderate", "high"]
    points: Score
    explanation: str
    detection_source: str = "nlp"
    confidence: Confidence | None = None
