from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from backend.app import google_auth as google
from backend.app.main import app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(google, "CLIENT", "test-client")
    monkeypatch.setattr(google, "CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(google, "SITE", "http://localhost:5177")
    monkeypatch.setattr(google, "REDIRECT", "http://localhost:8017" + google.CALLBACK)
    with TestClient(app, headers={"X-CallSentry": "1"}, follow_redirects=False) as c:
        yield c


def start(c, destination="dashboard"):
    r = c.post("/api/auth/google/start", params={"destination": destination})
    url = urlsplit(r.json()["url"])
    assert url.hostname == "accounts.google.com"
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert q["redirect_uri"] == google.REDIRECT
    assert q["code_challenge_method"] == "S256"
    assert "test-secret" not in r.text and "code_verifier" not in q
    return q


def finish(c, q, **changes):
    claims = dict(
        sub="test-123",
        email="sample@example.com",
        email_verified=True,
        name="Example",
        nonce=q["nonce"],
    )
    claims.update(changes)
    with (
        patch.object(google.httpx, "post") as post,
        patch.object(
            google.id_token, "verify_oauth2_token", return_value=claims
        ) as verify,
    ):
        post.return_value.json.return_value = {"id_token": "signed"}
        response = c.get(
            google.CALLBACK, params={"state": q["state"], "code": "example"}
        )
        assert response.status_code == 303
        assert verify.call_args.args[2] == "test-client"
        assert post.call_args.kwargs["data"]["code_verifier"]
        return response.headers["location"]


def test_new_and_returning_google_user(client):
    c = client
    assert finish(c, start(c, "upload")).endswith("/upload")
    u = c.get("/api/users/me").json()
    assert u["email"] == "sample@example.com"
    assert c.get("/api/settings").json()["retain_audio"] is False
    c.post("/api/auth/logout")
    assert finish(c, start(c)).endswith("/dashboard")
    assert c.get("/api/users/me").json()["id"] == u["id"]
    assert c.delete("/api/users/me").is_success


def test_google_account_link(client):
    c = client
    data = dict(
        email="sample@example.com", password="secure-test-123", full_name="Local"
    )
    u = c.post("/api/auth/register", json=data).json()
    c.post("/api/auth/logout")
    assert finish(c, start(c)).endswith("google=existing")
    assert c.get("/api/users/me").status_code == 401
    assert c.post("/api/auth/google/start?destination=settings").status_code == 401
    assert c.post("/api/auth/login", json=data).is_success
    assert finish(c, start(c, "settings"), email="other@example.com").endswith(
        "google=failed"
    )
    assert finish(c, start(c, "settings")).endswith("google=linked")
    c.post("/api/auth/logout")
    assert finish(c, start(c)).endswith("/dashboard")
    assert c.get("/api/users/me").json()["id"] == u["id"]
    c.delete("/api/users/me")


def test_google_rejects_bad_session(client):
    c = client
    q = start(c)
    with patch.object(google, "exchange") as exchange:
        r = c.get(google.CALLBACK, params={"state": "wrong", "code": "bad"})
        assert r.headers["location"].endswith("google=failed")
        c.get(google.CALLBACK, params={"state": q["state"], "code": "bad"})
        exchange.assert_not_called()
    assert finish(c, start(c), nonce="wrong").endswith("google=failed")
    assert finish(c, start(c), email_verified=False).endswith("google=failed")
    assert c.get("/api/users/me").status_code == 401
