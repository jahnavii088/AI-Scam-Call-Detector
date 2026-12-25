import asyncio
import os

from ..app.database import connect
from ..app.database.indexes import create_indexes


async def main():
    async with connect(os.getenv("MONGODB_INIT_URI")) as d:
        await create_indexes(d)
        print("Indexes ready.")


if __name__ == "__main__":
    asyncio.run(main())
