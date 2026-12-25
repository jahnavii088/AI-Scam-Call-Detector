"""Google OpenID Connect authorization code flow. Only the subject binding persists."""

import asyncio
import base64
import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from pydantic import BaseModel, EmailStr, Field, StrictBool
from pymongo.errors import DuplicateKeyError

from .auth import current, hasher, issue
from .core.config import PROD, SECRET
from .database import db, now, oid
from .models.user import User
from .repositories.audit_repository import AuditRepository
from .repositories.user_repository import UserRepository

router = APIRouter(prefix="/api/auth/google")
CLIENT = os.getenv("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
SITE = os.getenv("PUBLIC_URL", "http://localhost:5177").rstrip("/")
CALLBACK = "/api/auth/google/callback"
REDIRECT = os.getenv("GOOGLE_REDIRECT_URI") or SITE + CALLBACK
COOKIE = "google_flow"


class StripCode(logging.Filter):
    def filter(self, record):
        if (
            isinstance(record.args, tuple)
            and len(record.args) == 5
            and str(record.args[2]).startswith(CALLBACK + "?")
        ):
            record.args = (*record.args[:2], CALLBACK, *record.args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(StripCode())


class Identity(BaseModel):
    sub: str = Field(min_length=1, max_length=255)
    email: EmailStr
    email_verified: StrictBool
    nonce: str
    name: str = ""


@router.get("/config")
def config():
    return {
        "enabled": bool(
            CLIENT
            and CLIENT_SECRET
            and (
                not PROD
                or (SITE.startswith("https://") and REDIRECT.startswith("https://"))
            )
        )
    }


@router.post("/start")
async def start(
    request: Request,
    response: Response,
    destination: Literal["dashboard", "upload", "settings"] = "dashboard",
    s=Depends(db),
):
    if not config()["enabled"]:
        raise HTTPException(503, "Google sign-in is not configured.")
    flow = dict(
        state=secrets.token_urlsafe(32),
        nonce=secrets.token_urlsafe(32),
        verifier=secrets.token_urlsafe(64),
        destination=destination,
        aud="google-flow",
        exp=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    if destination == "settings":
        user = await current(request, s)
        flow.update(link=str(user.id), version=user.version)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(flow["verifier"].encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    response.set_cookie(
        COOKIE,
        jwt.encode(flow, SECRET, algorithm="HS256"),
        max_age=600,
        path=CALLBACK,
        httponly=True,
        secure=PROD,
        samesite="lax",
    )
    params = dict(
        client_id=CLIENT,
        redirect_uri=REDIRECT,
        response_type="code",
        scope="openid email profile",
        prompt="select_account",
        state=flow["state"],
        nonce=flow["nonce"],
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    return {"url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)}


def exchange(code, verifier):
    result = httpx.post(
        "https://oauth2.googleapis.com/token",
        timeout=12,
        data={
            "code": code,
            "client_id": CLIENT,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": REDIRECT,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
    )
    result.raise_for_status()
    claims = id_token.verify_oauth2_token(
        result.json()["id_token"], GoogleRequest(), CLIENT
    )
    return Identity.model_validate(claims)


def finish(path):
    response = RedirectResponse(SITE + path, status_code=303)
    response.delete_cookie(
        COOKIE, path=CALLBACK, secure=PROD, httponly=True, samesite="lax"
    )
    return response


@router.get("/callback")
async def callback(request: Request, s=Depends(db)):
    failure = "/login?google=failed"
    try:
        flow = jwt.decode(
            request.cookies.get(COOKIE, ""),
            SECRET,
            algorithms=["HS256"],
            audience="google-flow",
            options={"require": ["exp", "aud"]},
        )
        if not config()["enabled"] or not secrets.compare_digest(
            flow["state"], request.query_params.get("state", "")
        ):
            return finish(failure)
        linking = flow.get("link")
        if linking:
            failure = "/settings?google=failed"
        if "error" in request.query_params or not request.query_params.get("code"):
            return finish(failure)
        identity = await asyncio.to_thread(
            exchange, request.query_params["code"], flow["verifier"]
        )
        if not identity.email_verified or not secrets.compare_digest(
            identity.nonce, flow["nonce"]
        ):
            return finish(failure)
        email = identity.email.lower()
        users = UserRepository(s)
        binding = await users.find({"google_subject": identity.sub})
        if linking:
            user = await users.find({"_id": oid(linking), "is_active": True})
            if (
                not user
                or user.version != flow["version"]
                or user.email != email
                or (binding and binding.id != user.id)
                or user.google_subject not in (None, identity.sub)
            ):
                return finish(failure)
            await users.update(user, google_subject=identity.sub, is_verified=True)
            await AuditRepository(s).log("google_linked", user.id)
            return finish("/settings?google=linked")
        if binding:
            if not binding.is_active or binding.email != email:
                return finish(failure)
            user = await users.update(binding, last_login=now())
        else:
            if await users.by_email(email):
                return finish("/login?google=existing")
            user = User(
                email=email,
                full_name=(identity.name.strip() or email.split("@")[0])[:80],
                password_hash=await asyncio.to_thread(
                    hasher.hash, secrets.token_urlsafe(48)
                ),
                google_subject=identity.sub,
                is_verified=True,
                last_login=now(),
            )
            await users.register(user)
        await AuditRepository(s).log("login", user.id)
        response = finish("/" + flow["destination"])
        issue(user, response)
        return response
    except (
        ValueError,
        TypeError,
        KeyError,
        GoogleAuthError,
        httpx.HTTPError,
        jwt.InvalidTokenError,
        DuplicateKeyError,
    ):
        await AuditRepository(s).log("login", failed=True)
        return finish(failure)
