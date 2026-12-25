from typing import Annotated, Literal

from bson import ObjectId
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, WithJsonSchema

from ..database import now

Id = Annotated[ObjectId, WithJsonSchema({"bsonType": "objectId"})]
Score = Annotated[int, Field(ge=0, le=100, strict=True)]
Confidence = Annotated[float, Field(ge=0, le=1)]
Risk = Literal["low", "moderate", "high", "inconclusive"]


class Model(BaseModel):
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        extra="forbid",
        allow_inf_nan=False,
        populate_by_name=True,
    )

    def doc(self):
        return self.model_dump(by_alias=True)


class Document(Model):
    id: Id = Field(default_factory=ObjectId, alias="_id")
    created_at: AwareDatetime = Field(default_factory=now)


class Owned(Document):
    user_id: Id


class Result(Owned):
    analysis_id: Id
