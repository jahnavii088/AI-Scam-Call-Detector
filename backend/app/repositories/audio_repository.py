from ..database import now
from .base import Repository


class AudioRepository(Repository):
    name = "audio_recordings"

    async def available(self, id, user, session=None):
        a = await self.owned(id, user, session)
        if a.upload_status != "completed" or a.expires_at <= now():
            from fastapi import HTTPException

            raise HTTPException(410, "Recording unavailable or expired.")
        return a
