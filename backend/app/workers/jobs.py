import asyncio
import logging
import os
import time
from datetime import timedelta

from celery import Celery
from celery.signals import worker_process_shutdown, worker_shutdown

from ai import context, report, risk, speech

from ..database import atomic, now, oid
from ..database.connection import NAME, client
from ..models.analysis import Analysis
from ..repositories.analysis_repository import AnalysisRepository
from ..repositories.audio_repository import AudioRepository
from ..repositories.audit_repository import AuditRepository
from ..repositories.settings_repository import SettingsRepository
from ..services import results, retention, storage

broker = os.getenv("REDIS_URL")
celery = Celery("callsentry", broker=broker)
celery.conf.update(
    task_ignore_result=True,
    beat_schedule={"purge": {"task": "cleanup", "schedule": 300.0}},
)
ORDER = [
    "pending",
    "preprocessing",
    "transcribing",
    "analyzing_content",
    "analyzing_acoustics",
    "calculating_risk",
    "generating_report",
    "completed",
]


async def failed(d, j):
    changed = await AnalysisRepository(d).transition(
        j.id,
        j.status,
        "failed",
        j.progress,
        error_message="Analysis failed. Check recording and model availability, then retry before expiry.",
    )
    if changed:
        await AuditRepository(d).log(
            "analysis_failed", j.user_id, "analysis", j.id, failed=True
        )


async def process(d, id):
    repo = AnalysisRepository(d)
    j = await repo.transition(oid(id), "pending", "preprocessing", 0)
    if not j:
        return
    started = time.monotonic()

    async def step(stage):
        nonlocal j
        next_job = await repo.transition(
            j.id, j.status, stage, (ORDER.index(stage) - 1) * 100 // (len(ORDER) - 2)
        )
        if not next_job:
            raise RuntimeError("Job no longer active")
        j = next_job

    try:
        a = await AudioRepository(d).available(j.audio_id, j.user_id)
        raw = await asyncio.to_thread(
            lambda: speech.decode(
                storage.read(a.storage_key), a.file_name.split(".")[-1].lower()
            )
        )
        x = await asyncio.to_thread(speech.prepare, raw)
        await step("transcribing")
        rows, language, prob = await asyncio.to_thread(speech.transcribe, x, a.language)
        await step("analyzing_content")
        words = sum(len(r["text"].split()) for r in rows)
        async with asyncio.TaskGroup() as group:
            acoustic = group.create_task(
                asyncio.to_thread(speech.acoustic, raw, x, words)
            )
            flags, category = await asyncio.to_thread(risk.extract, rows)
            semantic = (
                await asyncio.to_thread(context.analyze, rows, flags)
                if language == "en"
                else None
            )
            await step("analyzing_acoustics")
        metrics = acoustic.result()
        await step("calculating_risk")
        score, level, reason = risk.assess(rows, language, metrics, flags)
        if score is None:
            category = "Unknown"
        await step("generating_report")
        narrative = await asyncio.to_thread(
            report.report, rows, flags, category, reason, level
        )
        segments = results.make_segments(rows)
        metadata = {
            "language_probability": prob,
            "context": semantic,
            "audio_quality": metrics["quality_metadata"]["quality"],
            "transcription_uncertainty": "high"
            if not rows or any(r["confidence"] < 0.55 for r in rows)
            else "low",
        }

        async def commit(session):
            prefs = await SettingsRepository(d).get(j.user_id, session)
            end = now()
            final = Analysis.model_validate(
                {
                    **j.doc(),
                    "status": "completed",
                    "progress": 100,
                    "current_stage": "completed",
                    "completed_at": end,
                    "risk_score": score,
                    "linguistic_score": score,
                    "risk_level": level.lower(),
                    "scam_category": category,
                    "processing_time_seconds": time.monotonic() - started,
                    "expires_at": None
                    if prefs.retain_reports
                    else end + timedelta(hours=1),
                }
            )
            change = await repo.replace(
                {"_id": j.id, "status": j.status, "user_id": j.user_id}, final, session
            )
            if not change.matched_count:
                raise RuntimeError("Job cancelled")
            await results.save_results(
                d,
                session,
                final,
                segments,
                flags,
                metrics,
                language,
                metadata,
                narrative,
            )
            others = await d.analyses.find_one(
                {"audio_id": a.id, "status": {"$in": ORDER[:-1]}}, session=session
            )
            expiry = (
                end + timedelta(days=prefs.audio_retention_days)
                if prefs.retain_audio
                else (a.expires_at if others else end)
            )
            await d.audio_recordings.update_one(
                {"_id": a.id, "upload_status": "completed"},
                {"$set": {"expires_at": expiry}},
                session=session,
            )
            await AuditRepository(d).log(
                "analysis_completed", j.user_id, "analysis", j.id, session=session
            )
            return not prefs.retain_audio and not others

        remove = await atomic(d, commit)
    except Exception as exc:
        logging.error("Analysis failed during %s (%s)", j.status, type(exc).__name__)
        await failed(d, j)
        return
    if remove:
        try:
            await retention.remove_blob(d, a, expired=True)
        except Exception:
            logging.warning("Recording cleanup scheduled for retry")


# The async driver is bound to the process-local worker loop, never shared across forks.
_runner = None
_client = None


def execute(operation, *args):
    global _runner, _client
    if _runner is None:
        _runner = asyncio.Runner()
        _client = client()
    return _runner.run(operation(_client[NAME], *args))


@worker_process_shutdown.connect
@worker_shutdown.connect
def close_worker(**kwargs):
    global _runner, _client
    if _runner:
        _runner.run(_client.close())
        _runner.close()
        _runner = _client = None


@celery.task
def run(id):
    execute(process, id)


@celery.task(name="cleanup")
def cleanup():
    execute(retention.cleanup)


async def enqueue(request, d, j):
    if broker:
        try:
            await asyncio.to_thread(run.delay, str(j.id))
        except Exception:
            await failed(d, j)
    else:

        async def local():
            async with request.state.slot:
                await process(d, j.id)

        task = asyncio.create_task(local())
        request.state.tasks.add(task)
        task.add_done_callback(request.state.tasks.discard)
    return {"id": str(j.id)}
