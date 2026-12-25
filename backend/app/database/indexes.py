from pymongo import IndexModel as I


def by_date(date="created_at"):
    return I([("user_id", 1), (date, -1), ("_id", -1)])


def unique(field):
    return I(field, unique=True)


INDEXES = {
    "users": [
        unique("email"),
        I(
            "google_subject",
            unique=True,
            partialFilterExpression={"google_subject": {"$type": "string"}},
        ),
    ],
    "audio_recordings": [by_date(), I("expires_at"), unique("storage_key")],
    "analyses": [
        by_date(),
        I([("user_id", 1), ("risk_level", 1)]),
        I("audio_id"),
        I("status"),
        I("expires_at"),
    ],
    "transcripts": [
        I(
            "analysis_id",
            unique=True,
            partialFilterExpression={"analysis_id": {"$type": "objectId"}},
        ),
        I(
            [("parent_analysis_id", 1), ("part", 1)],
            unique=True,
            partialFilterExpression={"parent_analysis_id": {"$type": "objectId"}},
        ),
    ],
    "acoustic_features": [unique("analysis_id")],
    "scam_indicators": [
        I([("analysis_id", 1), ("start_time", 1)]),
        I("indicator_type"),
    ],
    "reports": [unique("analysis_id"), by_date("generated_at")],
    "user_settings": [unique("user_id")],
    "audit_logs": [by_date(), I("expires_at", expireAfterSeconds=0)],
}


async def create_indexes(database):
    for name, indexes in INDEXES.items():
        await database[name].create_indexes(indexes)
