import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import date as Date
from datetime import timedelta
from typing import Literal

from bson import ObjectId
from fastapi import (
    Depends,
    FastAPI,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.security import APIKeyHeader
from limits import parse
from limits.storage import storage_from_string
from limits.strategies import FixedWindowRateLimiter
from pydantic import BaseModel
from pymongo.errors import PyMongoError

from . import auth, google_auth
from .auth import current
from .database import atomic, connect, db, now, oid
from .database.initialize import initialize
from .models.analysis import STAGES
from .models.audio import Audio
from .repositories.analysis_repository import AnalysisRepository, row
from .repositories.audio_repository import AudioRepository
from .repositories.audit_repository import AuditRepository
from .services import results, retention, storage
from .services.pdf import pdf
from .workers.jobs import ORDER, broker, enqueue, speech

MAX = int(os.getenv("MAX_MB", "25")) * 1024 * 1024
limiter = FixedWindowRateLimiter(storage_from_string(broker or "memory://"))


async def sweep(d):
    while True:
        try:
            await retention.cleanup(d)
        except Exception:
            logging.warning("Cleanup temporarily unavailable")
        await asyncio.sleep(300)


@asynccontextmanager
async def lifespan(app):
    async with connect() as d:
        try:
            await d.command("ping")
            if os.getenv("ENV") == "test":
                await initialize(d)
        except PyMongoError:
            logging.error("Database unavailable during startup")
        tasks = set()
        scheduler = None if broker else asyncio.create_task(sweep(d))
        try:
            yield dict(database=d, slot=asyncio.Semaphore(1), tasks=tasks)
        finally:
            if scheduler:
                scheduler.cancel()
                await asyncio.gather(scheduler, return_exceptions=True)
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(
    title="CallSentry",
    lifespan=lifespan,
    description="For write operations use Authorize and enter 1 for X-CallSentry. Register or log in to set the session cookies.",
    dependencies=[Depends(APIKeyHeader(name="X-CallSentry", auto_error=False))],
)
app.include_router(auth.router)
app.include_router(google_auth.router)


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if request.method not in ["GET", "HEAD"]:
        if request.headers.get("x-callsentry") != "1":
            return JSONResponse({"detail": "Missing X-CallSentry header"}, 403)
        if path == "/api/audio/upload" and not request.headers.get("content-length"):
            return JSONResponse({"detail": "Content-Length is required."}, 411)
        if int(request.headers.get("content-length") or 0) > MAX + 65536:
            return JSONResponse({"detail": "File too large"}, 413)
        rate = (
            "15/minute" if path.startswith(("/api/auth", "/api/audio")) else "60/minute"
        )
        if not await asyncio.to_thread(
            limiter.hit,
            parse(rate),
            request.client.host,
            path
            if path.startswith("/api/auth/")
            else path.split("/")[2]
            if path.startswith("/api/")
            else "other",
        ):
            return JSONResponse({"detail": "Try again in a minute."}, 429)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    e = exc.errors()[0]
    return JSONResponse({"detail": str(e["loc"][-1]) + " · " + e["msg"]}, 422)


@app.exception_handler(PyMongoError)
async def database_error(request, exc):
    logging.error("MongoDB operation unavailable (%s)", type(exc).__name__)
    return JSONResponse(
        {"detail": "Database temporarily unavailable. Please retry."}, 503
    )


@app.get("/api/health")
async def health(d=Depends(db)):
    try:
        await d.command("ping")
    except PyMongoError:
        return JSONResponse({"status": "unavailable", "database": "unavailable"}, 503)
    return dict(
        status="ok",
        database="connected",
        max_bytes=MAX,
        max_seconds=speech.LIMIT,
        stages=[STAGES[i] for i in ORDER],
        external_ai=bool(os.getenv("OPENAI_API_KEY")),
    )


@app.post("/api/audio/upload")
async def upload(
    file: UploadFile,
    consent: bool = Form(...),
    description: str = Form("", max_length=300),
    language: Literal["auto", "en", "hi", "te"] = Form("auto"),
    u=Depends(current),
    d=Depends(db),
):
    if not consent:
        raise HTTPException(422, "Permission required.")
    name = (file.filename or "").split("/")[-1][:240]
    data = await file.read(MAX + 1)
    if len(data) > MAX:
        raise HTTPException(413, "File too large.")
    try:
        ext = name.rsplit(".", 1)[1].lower()
        duration = len(await asyncio.to_thread(speech.decode, data, ext)) / speech.SR
    except Exception:
        raise HTTPException(
            422,
            f"Use a valid WAV, MP3 or M4A file between 1 and {speech.LIMIT} seconds.",
        )
    id = ObjectId()
    a = Audio(
        id=id,
        user_id=u.id,
        storage_key=f"audio/{u.id}/{id}.{ext}",
        file_name=name,
        file_size_bytes=len(data),
        duration_seconds=duration,
        language=language,
        description=description,
        mime_type={"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4"}[ext],
        consent_confirmed=True,
        expires_at=now() + timedelta(hours=1),
    )

    async def commit(session):
        user = await d.users.update_one(
            {"_id": u.id, "is_active": True},
            {"$currentDate": {"updated_at": True}},
            session=session,
        )
        if not user.matched_count:
            raise HTTPException(401, "Account unavailable.")
        await AudioRepository(d).add(a, session)
        await AuditRepository(d).log(
            "audio_uploaded", u.id, "audio", id, session=session
        )

    await asyncio.to_thread(storage.put, a.storage_key, data)
    try:
        await atomic(d, commit)
    except Exception:
        await asyncio.to_thread(storage.remove, a.storage_key)
        raise
    return dict(id=str(id), duration=duration)


@app.get("/api/audio/{id}")
async def recording(id: str, u=Depends(current), d=Depends(db)):
    a = await AudioRepository(d).available(id, u.id)
    if storage.BUCKET:
        return RedirectResponse(
            await asyncio.to_thread(
                storage.client.generate_presigned_url,
                "get_object",
                Params={"Bucket": storage.BUCKET, "Key": a.storage_key},
                ExpiresIn=120,
            )
        )
    return Response(
        await asyncio.to_thread(storage.read, a.storage_key), media_type=a.mime_type
    )


@app.delete("/api/audio/{id}")
async def discard(id: str, u=Depends(current), d=Depends(db)):
    a = await AudioRepository(d).owned(id, u.id)
    await retention.remove_blob(d, a)
    if not await d.analyses.find_one({"audio_id": a.id}):
        await d.audio_recordings.delete_one({"_id": a.id, "user_id": u.id})
    return {"ok": True}


class Start(BaseModel):
    audio_id: str


@app.post("/api/analysis/start")
async def start(data: Start, request: Request, u=Depends(current), d=Depends(db)):
    j = await AnalysisRepository(d).start(
        u.id, oid(data.audio_id), "whisper-" + speech.MODEL.split("/")[-1]
    )
    return await enqueue(request, d, j)


@app.post("/api/analysis/{id}/retry")
async def retry(id: str, request: Request, u=Depends(current), d=Depends(db)):
    repo = AnalysisRepository(d)
    job = await repo.active(id, u.id)
    await AudioRepository(d).available(job.audio_id, u.id)
    j = await repo.transition(job.id, "failed", "pending", 0, error_message=None)
    if not j:
        raise HTTPException(409, "Only failed jobs can be retried.")
    return await enqueue(request, d, j)


@app.get("/api/analysis/{id}/status")
async def status(id: str, u=Depends(current), d=Depends(db)):
    j = await AnalysisRepository(d).active(id, u.id)
    return dict(
        id=str(j.id),
        status=STAGES[j.status],
        current_stage=j.current_stage,
        progress=j.progress,
        error=j.error_message,
    )


@app.get("/api/analysis/{id}")
@app.get("/api/reports/{id}")
async def detail(id: str, u=Depends(current), d=Depends(db)):
    j = await AnalysisRepository(d).active(id, u.id)
    a = await AudioRepository(d).owned(j.audio_id, u.id)
    data = row({**j.doc(), "audio": a.doc()})
    if j.status == "completed":
        data.update(await results.read_results(d, j))
    return data


@app.post("/api/reports/{id}/save")
async def save(id: str, u=Depends(current), d=Depends(db)):
    j = await AnalysisRepository(d).active(id, u.id)
    if j.status != "completed":
        raise HTTPException(409, "Report not ready.")
    await d.analyses.update_one(
        {"_id": j.id, "user_id": u.id}, {"$set": {"expires_at": None}}
    )
    return {"ok": True}


@app.get("/api/reports/{id}/download")
async def download(id: str, u=Depends(current), d=Depends(db)):
    data = await detail(id, u, d)
    if not data.get("report"):
        raise HTTPException(409, "Report not ready.")
    payload = await asyncio.to_thread(pdf, data)
    await AuditRepository(d).log("report_downloaded", u.id, "report", oid(id))
    return Response(
        payload,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="CallSentry.pdf"'},
    )


@app.delete("/api/reports/{id}")
@app.delete("/api/analysis/{id}")
async def delete(id: str, u=Depends(current), d=Depends(db)):
    j = await AnalysisRepository(d).owned(id, u.id)
    await retention.remove_job(d, j)
    return {"ok": True}


@app.delete("/api/users/me")
@app.delete("/api/reports")
@app.delete("/api/audio")
async def purge(
    request: Request, response: Response, u=Depends(current), d=Depends(db)
):
    scope = request.url.path.split("/")[-1]
    await retention.purge(d, u.id, "account" if scope == "me" else scope)
    if scope == "me":
        response.delete_cookie("access", path="/api")
        response.delete_cookie("refresh", path="/api/auth")
    return {"ok": True}


@app.get("/api/reports")
async def history(
    response: Response,
    q: str = Query("", max_length=240),
    risk_level: Literal["high", "moderate", "low", "inconclusive"] | None = None,
    date: Date | None = None,
    sort: Literal["newest", "oldest", "score"] = "newest",
    page: int = Query(1, ge=1, le=1000000),
    limit: int = Query(20, ge=1, le=100),
    u=Depends(current),
    d=Depends(db),
):
    rows, count = await AnalysisRepository(d).history(
        u.id, q, risk_level, date, sort, page, limit
    )
    response.headers["X-Total-Count"] = str(count)
    return rows


@app.get("/api/dashboard/recent")
async def recent(u=Depends(current), d=Depends(db)):
    return (await AnalysisRepository(d).history(u.id, limit=5))[0]


@app.get("/api/dashboard/statistics")
@app.get("/api/dashboard/risk-distribution")
async def stats(u=Depends(current), d=Depends(db)):
    return await AnalysisRepository(d).stats(u.id)
