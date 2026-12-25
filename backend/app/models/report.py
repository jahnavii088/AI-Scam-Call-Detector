from pydantic import AwareDatetime, Field

from .base import Result, Risk, Score, now


class Report(Result):
    summary: str = Field(min_length=1, max_length=6000)
    risk_score: Score | None
    risk_level: Risk
    scam_category: str
    risk_explanation: str = Field(min_length=1)
    key_findings: list[str]
    recommendations: list[str] = Field(min_length=1)
    limitations: list[str] = Field(min_length=1)
    generation_metadata: dict[str, str]
    generated_at: AwareDatetime = Field(default_factory=now)
