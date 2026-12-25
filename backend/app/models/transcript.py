from pydantic import Field, model_validator

from .base import Confidence, Id, Model, Owned


class Segment(Model):
    segment_id: str
    speaker: str | None = None
    start_time: float = Field(ge=0)
    end_time: float = Field(ge=0)
    text: str
    confidence: Confidence | None = None

    @model_validator(mode="after")
    def interval(self):
        if self.end_time < self.start_time:
            raise ValueError("Reversed interval")
        return self


class Transcript(Owned):
    analysis_id: Id | None = None
    parent_analysis_id: Id | None = None
    part: int = Field(default=0, ge=0)
    language: str
    transcription_model: str = "whisper"
    full_transcript: str
    segments: list[Segment]
    quality_metadata: dict

    @model_validator(mode="after")
    def reference(self):
        if (self.analysis_id is None) == (self.parent_analysis_id is None) or bool(
            self.part
        ) != bool(self.parent_analysis_id):
            raise ValueError("Invalid transcript chunk")
        return self
