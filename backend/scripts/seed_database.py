"""Opt-in seed for an isolated, explicitly named non-production database."""

import asyncio
import os
from datetime import timedelta
from pathlib import Path

from bson import ObjectId

from ..app.auth import hasher
from ..app.core.config import NAME
from ..app.database import connect, now
from ..app.models.audio import Audio
from ..app.models.user import User
from ..app.repositories.analysis_repository import AnalysisRepository
from ..app.repositories.audio_repository import AudioRepository
from ..app.repositories.user_repository import UserRepository
from ..app.services import storage
from ..app.workers.jobs import process, speech


def allowed():
    return (
        os.getenv("ENV") in ("development", "test")
        and NAME in ("callsentry_demo", "callsentry_test")
        and not storage.BUCKET
    )


async def main():
    if not allowed():
        raise SystemExit(
            "Seed refused. Use an isolated callsentry_demo or callsentry_test database, development/test mode and local storage."
        )
    password = os.getenv("DEMO_PASSWORD", "")
    if len(password) < 16:
        raise SystemExit("Set a unique DEMO_PASSWORD of at least 16 characters.")
    data = Path("frontend/public/example.wav").read_bytes()
    async with connect() as d:
        users = UserRepository(d)
        email = "synthetic-demo@example.com"
        if await users.by_email(email):
            raise SystemExit("Demo account already exists. No changes made.")
        user = await users.register(
            User(
                email=email,
                full_name="Synthetic demonstration",
                password_hash=hasher.hash(password),
            )
        )
        id = ObjectId()
        a = Audio(
            id=id,
            user_id=user.id,
            file_name="synthetic-example.wav",
            storage_key=f"audio/{user.id}/{id}.wav",
            file_size_bytes=len(data),
            duration_seconds=len(speech.decode(data, "wav")) / speech.SR,
            mime_type="audio/wav",
            language="en",
            description="Synthetic demonstration only",
            consent_confirmed=True,
            expires_at=now() + timedelta(hours=1),
        )
        await AudioRepository(d).add(a)
        storage.put(a.storage_key, data)
        repo = AnalysisRepository(d)
        job = await repo.start(user.id, a.id, "synthetic-whisper")
        await process(d, job.id)
        print(
            "Synthetic demonstration job:", (await repo.active(job.id, user.id)).status
        )


if __name__ == "__main__":
    asyncio.run(main())
