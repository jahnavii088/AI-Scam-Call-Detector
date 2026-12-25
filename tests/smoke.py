"""End-to-end test against a running API. Creates and deletes a dedicated account."""

import os
import secrets
import time
from pathlib import Path
from uuid import uuid4

import httpx


def run(base_url):
    with httpx.Client(
        base_url=base_url, timeout=45, headers={"X-CallSentry": "1"}
    ) as c:

        def call(method, url, **kwargs):
            return c.request(method, "/api" + url, **kwargs).raise_for_status()

        assert call("GET", "/health").json()["status"] == "ok"
        user = {
            "email": uuid4().hex + "@example.com",
            "full_name": "Smoke test",
            "password": secrets.token_urlsafe(24),
        }
        call("POST", "/auth/register", json=user)
        try:
            call(
                "PATCH",
                "/settings",
                json=dict(retain_audio=True, retain_reports=False, notifications=True),
            )
            wav = Path("frontend/public/example.wav").read_bytes()
            a = call(
                "POST",
                "/audio/upload",
                files={"file": ("sample.wav", wav)},
                data={"consent": "true", "language": "en"},
            ).json()["id"]
            j = call("POST", "/analysis/start", json={"audio_id": a}).json()["id"]
            for _ in range(180):
                result = call("GET", f"/analysis/{j}/status").json()
                if result["status"] == "Complete":
                    break
                if result["status"] == "Failed":
                    raise RuntimeError(result["error"])
                time.sleep(1)
            url = "/reports/" + j
            d = call("GET", url).json()
            assert d.get("report") and d["segments"] and d["expires"]
            assert all(
                any(
                    f["phrase"] in s["text"] and f["start"] == s["start"]
                    for s in d["segments"]
                )
                for f in d["flags"]
            )
            call("POST", url + "/save")
            assert not call("GET", url).json()["expires"]
            assert call("GET", url + "/download").content.startswith(b"%PDF")
            assert call("GET", "/audio/" + a, follow_redirects=True).content == wav
            call("DELETE", "/audio/" + a)
            assert not call("GET", url).json()["playable"]
            print("Analysis, evidence, playback, retention, save and PDF checks passed")
        finally:
            call("DELETE", "/users/me")


if __name__ == "__main__":
    run(os.getenv("BASE_URL", "http://127.0.0.1:8017"))
