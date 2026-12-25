import asyncio
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymongo.errors import ServerSelectionTimeoutError, WriteError

from backend.app.database import oid
from backend.app.database.collections import MODELS
from backend.app.database.initialize import initialize
from backend.app.main import app
from backend.app.models.analysis import Analysis
from backend.app.repositories.transcript_repository import TranscriptRepository
from backend.app.services.results import make_segments
from backend.app.services.retention import cleanup
from backend.app.workers.jobs import process
from backend.scripts import seed_database


@pytest.fixture
def user():
    with TestClient(app, headers={"X-CallSentry": "1"}) as c:
        email = uuid4().hex + "@example.com"
        data = dict(full_name="Synthetic", email=email.upper(), password=uuid4().hex)
        r = c.post("/api/auth/register", json=data).json()
        assert r["email"] == email
        assert (
            c.post("/api/auth/register", json={**data, "email": email}).status_code
            == 409
        )
        yield c, c.app_state["database"], oid(r["id"])
        c.delete("/api/users/me")


def recording(c):
    return c.post(
        "/api/audio/upload",
        files={
            "file": (
                "Synthetic [1].wav",
                Path("frontend/public/example.wav").read_bytes(),
            )
        },
        data={"consent": "true"},
    ).json()["id"]


def test_initialize_health_and_indexes(user):
    c, d, uid = user
    assert d.name == "callsentry_test"
    assert c.get("/api/health").json()["database"] == "connected"

    async def check():
        await initialize(d)
        await initialize(d)
        assert set(MODELS) <= set(await d.list_collection_names())
        assert await d.users.find_one({"_id": uid})
        indexes = await d.audit_logs.index_information()
        assert indexes["expires_at_1"]["expireAfterSeconds"] == 0
        assert all(
            "expireAfterSeconds" not in i
            for i in (await d.audio_recordings.index_information()).values()
        )
        with pytest.raises(WriteError):
            await d.users.update_one({"_id": uid}, {"$set": {"role": "owner"}})
        with pytest.raises(WriteError):
            await d.audit_logs.insert_one({"password": "never-allowed"})

    c.portal.call(check)
    with patch.object(
        type(d),
        "command",
        side_effect=ServerSelectionTimeoutError("sensitive connection details"),
    ):
        r = c.get("/api/health")
        assert r.status_code == 503 and "sensitive" not in r.text


def test_validation_and_chunks(user):
    c, d, uid = user
    assert c.get("/api/reports/not-an-id").status_code == 422
    assert c.get("/api/reports?risk_level=$ne").status_code == 422
    assert (
        c.post("/api/analysis/start", json={"audio_id": {"$ne": None}}).status_code
        == 422
    )
    assert c.get("/api/reports?limit=5000").status_code == 422
    with pytest.raises(ValidationError):
        Analysis(user_id=uid, audio_id=ObjectId(), model_version="v1", risk_score=101)
    segments = make_segments(
        [
            dict(
                start=i,
                end=i + 1,
                text="My password is SecretWord and the OTP is 123456. x@example.com",
            )
            for i in range(12)
        ]
    )
    assert all(
        t not in segments[0].text for t in ("SecretWord", "123456", "x@example.com")
    )

    async def check():
        repo = TranscriptRepository(d)
        id = ObjectId()
        await repo.save(uid, id, "en", segments, {}, None, limit=500)
        parts = await repo.read(uid, id)
        assert len(parts) > 1 and [s for p in parts for s in p.segments] == segments
        assert await d.transcripts.count_documents({"analysis_id": id}) == 1

    c.portal.call(check)


def test_shared_audio_progress_and_cascade(user):
    c, d, uid = user
    assert (
        c.patch(
            "/api/settings", json={"retain_audio": True, "audio_retention_days": 3}
        ).json()["audio_retention_days"]
        == 3
    )
    audio = recording(c)
    with patch(
        "backend.app.main.enqueue", side_effect=lambda request, d, j: {"id": str(j.id)}
    ):
        ids = [
            c.post("/api/analysis/start", json={"audio_id": audio}).json()["id"]
            for _ in range(2)
        ]
    transcript = (
        [
            dict(
                start=0,
                end=2,
                text="Please tell me your password right now.",
                confidence=0.9,
            )
        ],
        "en",
        1.0,
    )

    async def run():
        await asyncio.gather(process(d, ids[0]), process(d, ids[0]))
        await process(d, ids[1])
        assert await d.reports.count_documents({"user_id": uid}) == 2
        assert (
            await d.analyses.count_documents(
                {"user_id": uid, "status": "completed", "progress": 100}
            )
            == 2
        )
        with pytest.raises(WriteError):
            await d.analyses.update_one({"user_id": uid}, {"$set": {"risk_score": -1}})

    with patch("ai.speech.transcribe", return_value=transcript):
        c.portal.call(run)
    resp = c.get("/api/reports?q=[1]&limit=1&page=2&risk_level=high&sort=oldest")
    assert resp.headers["x-total-count"] == "2" and resp.json()[0]["id"] == ids[1]
    assert c.get("/api/reports?q=.*").json() == []
    assert c.get("/api/dashboard/statistics").json()["distribution"] == {"High": 2}
    assert c.delete("/api/analysis/" + ids[0]).is_success
    assert c.get("/api/audio/" + audio).is_success
    assert c.delete("/api/users/me").is_success

    async def check():
        for name in MODELS:
            assert not await d[name].find_one(
                {"_id": uid} if name == "users" else {"user_id": uid}
            )

    c.portal.call(check)


def test_storage_retry(user):
    c, d, uid = user
    id = recording(c)
    with patch("backend.app.services.storage.remove", side_effect=OSError()):
        assert c.delete("/api/audio/" + id).status_code == 503
        doc = c.portal.call(d.audio_recordings.find_one, {"_id": oid(id)})
        assert doc["upload_status"] == "deleting" and doc["audio_deleted_at"] is None
    c.portal.call(cleanup, d)
    assert not c.portal.call(d.audio_recordings.find_one, {"_id": oid(id)})


def test_seed_refuses_production(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    assert not seed_database.allowed()
