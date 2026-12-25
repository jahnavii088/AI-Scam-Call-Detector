import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from urllib.parse import parse_qsl

import certifi
from bson import ObjectId
from fastapi import HTTPException, Request
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from ..core.config import NAME, PROD


def now():
    return datetime.now(timezone.utc)


def oid(value):
    if not isinstance(value, (str, ObjectId)) or not ObjectId.is_valid(value):
        raise HTTPException(422, "Invalid resource identifier.")
    return ObjectId(value)


def db(request: Request):
    return request.state.database


def client(uri=None):
    uri = uri or os.getenv("MONGODB_URI", "")
    options = dict(
        appname="CallSentry",
        tz_aware=True,
        maxPoolSize=int(os.getenv("MONGODB_POOL_SIZE", "30")),
        minPoolSize=0,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        waitQueueTimeoutMS=5000,
        socketTimeoutMS=30000,
        retryWrites=True,
    )
    if not uri:
        raise RuntimeError("MONGODB_URI is missing")
    query = dict((k.lower(), v.lower()) for k, v in parse_qsl(uri.partition("?")[2]))
    if PROD and (not uri.startswith("mongodb+srv://") or "@" not in uri):
        raise RuntimeError("Production requires an authenticated Atlas SRV URI")
    if any(
        query.get(k) == "true"
        for k in [
            "tlsinsecure",
            "tlsallowinvalidcertificates",
            "tlsallowinvalidhostnames",
        ]
    ) or any(query.get(k) == "false" for k in ["tls", "ssl"]):
        raise RuntimeError("Insecure TLS settings are forbidden")
    if uri.startswith("mongodb+srv://") or query.get("tls") == "true" or PROD:
        options.update(
            tls=True, tlsCAFile=os.getenv("MONGODB_CA_FILE") or certifi.where()
        )
    elif not uri.partition("://")[2].split("/")[0].split("@")[-1].split(":")[0] in (
        "127.0.0.1",
        "localhost",
        "mongo",
    ):
        raise RuntimeError("TLS is required outside local development")
    try:
        return AsyncMongoClient(uri, **options)
    except (PyMongoError, ValueError):
        raise RuntimeError("Invalid MongoDB configuration") from None


@asynccontextmanager
async def connect(uri=None):
    c = client(uri)
    try:
        yield c[NAME]
    finally:
        await c.close()


async def atomic(database, operation):
    async with database.client.start_session() as session:
        return await session.with_transaction(operation)
