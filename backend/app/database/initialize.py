import asyncio
import os

from pymongo.errors import OperationFailure

from .collections import MODELS, schema
from .connection import connect
from .indexes import create_indexes


async def initialize(database):
    await database.command("ping")
    existing = await database.list_collection_names()
    for name, model in MODELS.items():
        validator = schema(model)
        if name not in existing:
            try:
                await database.create_collection(
                    name, validator=validator, check_exists=False
                )
                continue
            except OperationFailure as e:
                if e.code != 48:
                    raise
        await database.command(
            "collMod",
            name,
            validator=validator,
            validationLevel="strict",
            validationAction="error",
        )
    await create_indexes(database)
    await database.command("ping")


async def main():
    async with connect(os.getenv("MONGODB_INIT_URI")) as database:
        await initialize(database)
        print("Connected. Validators and indexes ready for", ", ".join(MODELS))


def run():
    try:
        asyncio.run(main())
    except Exception as e:
        raise SystemExit(
            f"MongoDB initialization failed ({type(e).__name__}, code {getattr(e, 'code', None)}). Check URI, network, TLS and permissions."
        ) from None
