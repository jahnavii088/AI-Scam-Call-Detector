from ..database import atomic, now
from ..models.settings import Settings
from .audit_repository import AuditRepository
from .base import Repository


class UserRepository(Repository):
    name = "users"

    async def by_email(self, email):
        return await self.find({"email": email.strip().lower()})

    async def register(self, user, prefs=None):
        async def insert(session):
            await self.add(user, session)
            await self.db.user_settings.insert_one(
                (prefs or Settings(user_id=user.id)).doc(), session=session
            )
            await AuditRepository(self.db).log("registration", user.id, session=session)

        await atomic(self.db, insert)
        return user

    async def update(self, user, **changes):
        doc = await self.collection.find_one_and_update(
            {"_id": user.id, "version": user.version, "is_active": True},
            {"$set": {**changes, "updated_at": now()}},
            return_document=True,
        )
        if not doc:
            from fastapi import HTTPException

            raise HTTPException(401, "Session expired.")
        return self.model.model_validate(doc)
