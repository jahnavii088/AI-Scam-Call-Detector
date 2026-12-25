from ..models.acoustic import Acoustic
from ..models.analysis import Analysis
from ..models.audio import Audio
from ..models.audit import Audit
from ..models.indicator import Indicator
from ..models.report import Report
from ..models.settings import Settings
from ..models.transcript import Transcript
from ..models.user import User

MODELS = dict(
    users=User,
    audio_recordings=Audio,
    analyses=Analysis,
    transcripts=Transcript,
    acoustic_features=Acoustic,
    scam_indicators=Indicator,
    reports=Report,
    user_settings=Settings,
    audit_logs=Audit,
)


def schema(model):
    """Translate the Pydantic subset used by our documents to MongoDB draft 4."""
    source = model.model_json_schema(by_alias=True)

    def bson(s):
        if "$ref" in s:
            return bson(source["$defs"][s["$ref"].split("/")[-1]])
        out = {
            k: s[k]
            for k in (
                "bsonType",
                "minimum",
                "maximum",
                "exclusiveMinimum",
                "minLength",
                "maxLength",
                "pattern",
                "minItems",
                "enum",
                "required",
            )
            if k in s
        }
        if "exclusiveMinimum" in out:
            out.update(minimum=s["exclusiveMinimum"], exclusiveMinimum=True)
        if "const" in s:
            out["enum"] = [s["const"]]
        if "type" in s:
            out["bsonType"] = (
                "date"
                if s.get("format") == "date-time"
                else {
                    "number": ["double", "int", "long"],
                    "integer": ["int", "long"],
                    "boolean": "bool",
                }.get(s["type"], s["type"])
            )
        if "properties" in s:
            out["properties"] = {k: bson(v) for k, v in s["properties"].items()}
            out["additionalProperties"] = False
            if out["properties"]:
                out["required"] = list(out["properties"])
        if "items" in s:
            out["items"] = bson(s["items"])
        if "anyOf" in s:
            out["anyOf"] = [bson(a) for a in s["anyOf"]]
        return out

    result = bson(source)
    if model == Transcript:
        result["oneOf"] = [
            {
                "properties": {
                    "analysis_id": {"bsonType": "objectId"},
                    "parent_analysis_id": {"bsonType": "null"},
                    "part": {"enum": [0]},
                }
            },
            {
                "properties": {
                    "analysis_id": {"bsonType": "null"},
                    "parent_analysis_id": {"bsonType": "objectId"},
                    "part": {"minimum": 1},
                }
            },
        ]
    return {"$jsonSchema": result}
