from fastapi import HTTPException

from ..database import oid
from ..database.collections import MODELS


class Repository:
    name: str

    def __init__(self, database):
        self.db = database
        self.collection = database[self.name]
        self.model = MODELS[self.name]

    async def add(self, value, session=None):
        item = self.model.model_validate(value)
        await self.collection.insert_one(item.doc(), session=session)
        return item

    async def find(self, query, session=None):
        doc = await self.collection.find_one(query, session=session)
        return self.model.model_validate(doc) if doc else None

    async def owned(self, resource, user_id, session=None):
        result = await self.find(
            {"_id": oid(resource), "user_id": oid(user_id)}, session
        )
        if not result:
            raise HTTPException(404, "Item unavailable.")
        return result

    async def replace(self, query, value, session=None):
        item = self.model.model_validate(value)
        return await self.collection.replace_one(query, item.doc(), session=session)

    async def delete(self, query, session=None):
        return await self.collection.delete_many(query, session=session)
