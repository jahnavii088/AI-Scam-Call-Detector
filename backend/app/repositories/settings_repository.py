from ..database import now
from .base import Repository


class SettingsRepository(Repository):
    name = "user_settings"

    async def get(self, user, session=None):
        return await self.find({"user_id": user}, session)

    async def update(self, user, changes):
        current = await self.get(user)
        values = current.doc()
        if "notifications" in changes:
            n = changes.pop("notifications")
            values["notifications"].update(
                {"analysis_completed": n} if isinstance(n, bool) else n
            )
        values.update(changes, updated_at=now())
        if not values["retain_audio"]:
            values["audio_retention_days"] = 0
        elif not values["audio_retention_days"]:
            values["audio_retention_days"] = 7
        await self.replace({"user_id": user}, values)
        return await self.get(user)
