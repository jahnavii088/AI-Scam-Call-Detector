import re
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from ..database import atomic, now
from ..models.analysis import STAGES, Analysis
from .audio_repository import AudioRepository
from .audit_repository import AuditRepository
from .base import Repository


def live(user):
    return {
        "user_id": user,
        "$or": [{"expires_at": None}, {"expires_at": {"$gt": now()}}],
    }


def row(j):
    a = j["audio"]
    return dict(
        id=str(j["_id"]),
        audio_id=str(a["_id"]),
        created_at=j["created_at"].replace(tzinfo=None),
        expires=j["expires_at"],
        file_name=a["file_name"],
        file_size=a["file_size_bytes"],
        description=a["description"],
        duration=a["duration_seconds"],
        playable=a["upload_status"] == "completed" and a["expires_at"] > now(),
        status=STAGES[j["status"]],
        progress=j["progress"],
        error=j["error_message"],
        risk_level=(j["risk_level"] or "").title(),
        risk_score=j["risk_score"],
        scam_category=j["scam_category"],
        model_version=j["model_version"],
    )


class AnalysisRepository(Repository):
    name = "analyses"

    async def start(self, user, audio_id, version):
        async def create(session):
            a = await AudioRepository(self.db).available(audio_id, user, session)
            # Serialize starts with removal of the same object.
            result = await self.db.audio_recordings.update_one(
                {"_id": a.id, "upload_status": "completed"},
                {"$currentDate": {"last_analysis_at": True}},
                session=session,
            )
            if not result.matched_count:
                raise HTTPException(409, "Recording unavailable.")
            job = await self.add(
                Analysis(
                    user_id=user,
                    audio_id=a.id,
                    model_version=version,
                    expires_at=a.expires_at,
                ),
                session,
            )
            await AuditRepository(self.db).log(
                "analysis_started", user, "analysis", job.id, session=session
            )
            return job

        return await atomic(self.db, create)

    async def active(self, id, user):
        job = await self.owned(id, user)
        if job.expires_at and job.expires_at <= now():
            raise HTTPException(404, "Analysis expired.")
        return job

    async def transition(self, id, expected, status, progress, **fields):
        query = {"_id": id, "status": expected}
        values = dict(status=status, current_stage=status, progress=progress, **fields)
        doc = await self.collection.find_one_and_update(
            query, {"$set": values}, return_document=True
        )
        return self.model.model_validate(doc) if doc else None

    async def history(
        self, user, q="", risk=None, date=None, sort="newest", page=1, limit=20
    ):
        match = live(user)
        if risk:
            match["risk_level"] = risk
        if date:
            start = datetime.combine(date, datetime.min.time(), tzinfo=timezone.utc)
            match["created_at"] = {"$gte": start, "$lt": start + timedelta(days=1)}
        direction = 1 if sort == "oldest" else -1
        order = {"created_at": direction, "_id": direction}
        if sort == "score":
            order = {"risk_score": -1, **order}
        pipeline = [
            {"$match": match},
            {"$sort": order},
            {
                "$lookup": {
                    "from": "audio_recordings",
                    "localField": "audio_id",
                    "foreignField": "_id",
                    "as": "audio",
                }
            },
            {"$unwind": "$audio"},
            {"$match": {"audio.user_id": user}},
        ]
        if q:
            regex = {"$regex": re.escape(q), "$options": "i"}
            pipeline.append(
                {
                    "$match": {
                        "$or": [
                            {"audio.file_name": regex},
                            {"audio.description": regex},
                        ]
                    }
                }
            )
        pipeline.append(
            {
                "$facet": {
                    "rows": [{"$skip": (page - 1) * limit}, {"$limit": limit}],
                    "count": [{"$count": "n"}],
                }
            }
        )
        result = await (await self.collection.aggregate(pipeline)).next()
        return [row(j) for j in result["rows"]], (result["count"] or [{"n": 0}])[0]["n"]

    async def stats(self, user):
        pipeline = [
            {"$match": {**live(user), "status": "completed"}},
            {
                "$facet": {
                    "distribution": [
                        {"$group": {"_id": "$risk_level", "n": {"$sum": 1}}}
                    ],
                    "activity": [
                        {
                            "$group": {
                                "_id": {
                                    "$dateToString": {
                                        "format": "%Y-%m-%d",
                                        "date": "$created_at",
                                    }
                                },
                                "n": {"$sum": 1},
                            }
                        }
                    ],
                }
            },
        ]
        result = await (await self.collection.aggregate(pipeline)).next()
        counts = {r["_id"].title(): r["n"] for r in result["distribution"]}
        return dict(
            total=sum(counts.values()),
            distribution=counts,
            activity={r["_id"]: r["n"] for r in result["activity"]},
        )
