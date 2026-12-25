import asyncio
import logging

from fastapi import HTTPException

from ..database import atomic, now
from ..models.audio import Audio
from ..repositories.audit_repository import AuditRepository
from . import storage


async def remove_blob(d, a, *, expired=False):
    # Preserve the reference until the object store confirms deletion.
    match = {"_id": a.id, "user_id": a.user_id, "audio_deleted_at": None}
    if expired:
        match["expires_at"] = {"$lte": now()}
    updated = await d.audio_recordings.update_one(
        match, {"$set": {"upload_status": "deleting", "expires_at": now()}}
    )
    if not updated.matched_count:
        return
    try:
        await asyncio.to_thread(storage.remove, a.storage_key)
    except Exception:
        raise HTTPException(503, "Storage deletion pending. Retry shortly.") from None
    changed = await d.audio_recordings.update_one(
        {"_id": a.id, "audio_deleted_at": None},
        {"$set": {"upload_status": "deleted", "audio_deleted_at": now()}},
    )
    if changed.modified_count:
        await AuditRepository(d).log("recording_deleted", a.user_id, "audio", a.id)


async def remove_job(d, job, *, expired=False):
    user = job.user_id

    async def delete(session):
        match = {"_id": job.id, "user_id": user}
        if expired:
            match["expires_at"] = {"$lte": now()}
        removed = await d.analyses.delete_one(match, session=session)
        if not removed.deleted_count:
            return False
        for name in ("transcripts", "acoustic_features", "scam_indicators", "reports"):
            await d[name].delete_many(
                {"user_id": user, "analysis_id": job.id}, session=session
            )
        await d.transcripts.delete_many(
            {"user_id": user, "parent_analysis_id": job.id}, session=session
        )
        await AuditRepository(d).log(
            "report_deleted", user, "report", job.id, session=session
        )
        if await d.analyses.find_one({"audio_id": job.audio_id}, session=session):
            return False
        await d.audio_recordings.update_one(
            {"_id": job.audio_id, "user_id": user},
            {"$set": {"upload_status": "deleting", "expires_at": now()}},
            session=session,
        )
        return True

    if await atomic(d, delete):
        raw = await d.audio_recordings.find_one({"_id": job.audio_id, "user_id": user})
        if raw:
            await remove_blob(d, Audio.model_validate(raw))
            await d.audio_recordings.delete_one(
                {
                    "_id": job.audio_id,
                    "user_id": user,
                    "audio_deleted_at": {"$ne": None},
                }
            )


async def purge(d, user, scope):
    if scope == "account":
        await d.users.update_one(
            {"_id": user}, {"$set": {"is_active": False, "deletion_pending": True}}
        )
    async for raw in d.audio_recordings.find(
        {"user_id": user, "audio_deleted_at": None}
    ):
        await remove_blob(d, Audio.model_validate(raw))
    if scope == "audio":
        return

    async def delete(session):
        for name in (
            "analyses",
            "transcripts",
            "reports",
            "acoustic_features",
            "scam_indicators",
        ):
            await d[name].delete_many({"user_id": user}, session=session)
        await d.audio_recordings.delete_many(
            {"user_id": user, "audio_deleted_at": {"$ne": None}}, session=session
        )
        if scope == "account":
            if await d.audio_recordings.find_one({"user_id": user}, session=session):
                raise HTTPException(503, "Deletion pending.")
            await d.user_settings.delete_one({"user_id": user}, session=session)
            await d.audit_logs.delete_many({"user_id": user}, session=session)
            if (await d.users.delete_one({"_id": user}, session=session)).deleted_count:
                await AuditRepository(d).log("account_deleted", session=session)

    await atomic(d, delete)


async def cleanup(d):
    from ..models.analysis import Analysis

    async for user in d.users.find({"deletion_pending": True}):
        try:
            await purge(d, user["_id"], "account")
        except HTTPException:
            logging.warning("Account cleanup pending")
    async for raw in d.analyses.find({"expires_at": {"$lte": now()}}):
        try:
            await remove_job(d, Analysis.model_validate(raw), expired=True)
        except HTTPException:
            logging.warning("Expired analysis cleanup pending")
    async for raw in d.audio_recordings.find({"expires_at": {"$lte": now()}}):
        a = Audio.model_validate(raw)
        try:
            if not a.audio_deleted_at:
                await remove_blob(d, a, expired=True)
            if not await d.analyses.find_one({"audio_id": a.id}):
                await d.audio_recordings.delete_one(
                    {"_id": a.id, "audio_deleted_at": {"$ne": None}}
                )
        except HTTPException:
            logging.warning("Expired object cleanup pending")
