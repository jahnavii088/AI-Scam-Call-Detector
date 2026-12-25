import asyncio
import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
)
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from .core.config import PROD, SECRET
from .database import db, now, oid
from .models.settings import Notifications
from .models.user import User
from .repositories.audit_repository import AuditRepository
from .repositories.settings_repository import SettingsRepository
from .repositories.user_repository import UserRepository

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
dummy = hasher.hash(os.urandom(32))


class Email(BaseModel):
    email: EmailStr


class Login(Email):
    password: str = Field(min_length=1, max_length=128)


class Register(Login):
    full_name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    password: str = Field(min_length=10, max_length=128)


class Change(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=80, pattern=r"\S")
    current_password: str | None = Field(None, max_length=128)
    password: str | None = Field(None, min_length=10, max_length=128)


class Reset(BaseModel):
    token: str = Field(max_length=1000)
    password: str = Field(min_length=10, max_length=128)


class Preferences(BaseModel):
    notifications: bool | Notifications | None = None
    retain_audio: bool | None = None
    retain_reports: bool | None = None
    audio_retention_days: int | None = Field(None, ge=0, le=7)
    preferred_language: Literal["en", "hi", "te", "auto"] | None = None
    theme: Literal["light", "dark", "system"] | None = None


def verify(user, password):
    try:
        hasher.verify(user.password_hash if user else dummy, password or "")
    except VerificationError:
        raise HTTPException(401, "Incorrect email or password.")
    if not user:
        raise HTTPException(401, "Incorrect email or password.")


def token(u, kind, seconds):
    return jwt.encode(
        dict(
            sub=str(u.id),
            v=u.version,
            kind=kind,
            exp=datetime.now(timezone.utc) + timedelta(seconds=seconds),
        ),
        SECRET,
        algorithm="HS256",
    )


async def validate(s, value, kind):
    try:
        data = jwt.decode(value or "", SECRET, algorithms=["HS256"])
        u = await UserRepository(s).find({"_id": oid(data["sub"]), "is_active": True})
        if u and data["kind"] == kind and u.version == data["v"]:
            return u
    except (jwt.InvalidTokenError, KeyError):
        pass
    raise HTTPException(401, "Session or link expired. Please sign in again.")


async def current(request: Request, s=Depends(db)):
    return await validate(s, request.cookies.get("access"), "access")


def issue(u, r):
    for kind, ttl in [("access", 900), ("refresh", 604800)]:
        r.set_cookie(
            kind,
            token(u, kind, ttl),
            max_age=ttl,
            httponly=True,
            samesite="strict",
            secure=PROD,
            path="/api" if kind == "access" else "/api/auth",
        )
    return public(u)


def mail(email, link):
    msg = EmailMessage()
    msg["To"] = email
    msg["Subject"] = "Reset your CallSentry password"
    msg["From"] = os.environ["SMTP_FROM"]
    msg.set_content(
        "This link expires in 15 minutes. Ignore it if you did not request it.\n" + link
    )
    with smtplib.SMTP(
        os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=12
    ) as smtp:
        import ssl

        smtp.starttls(context=ssl.create_default_context())
        if os.getenv("SMTP_USER"):
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)


def public(u):
    return dict(
        id=str(u.id),
        email=u.email,
        full_name=u.full_name,
        role=u.role,
        is_verified=u.is_verified,
    )


@router.post("/auth/register")
async def register(data: Register, response: Response, s=Depends(db)):
    u = User(
        email=data.email,
        full_name=data.full_name.strip(),
        password_hash=await asyncio.to_thread(hasher.hash, data.password),
        last_login=now(),
    )
    try:
        await UserRepository(s).register(u)
    except DuplicateKeyError:
        raise HTTPException(409, "Email already registered.")
    return issue(u, response)


@router.post("/auth/login")
async def login(data: Login, response: Response, s=Depends(db)):
    users = UserRepository(s)
    u = await users.by_email(data.email)
    try:
        await asyncio.to_thread(verify, u if u and u.is_active else None, data.password)
    except HTTPException:
        await AuditRepository(s).log("login", u.id if u else None, failed=True)
        raise
    u = await users.update(u, last_login=now())
    await AuditRepository(s).log("login", u.id)
    return issue(u, response)


@router.post("/auth/refresh")
async def refresh(request: Request, response: Response, s=Depends(db)):
    return issue(await validate(s, request.cookies.get("refresh"), "refresh"), response)


@router.post("/auth/logout")
async def logout(response: Response, request: Request, s=Depends(db)):
    u = await validate(s, request.cookies.get("refresh"), "refresh")
    await UserRepository(s).update(u, version=u.version + 1)
    await AuditRepository(s).log("logout", u.id)
    response.delete_cookie("access", path="/api")
    response.delete_cookie("refresh", path="/api/auth")
    return {"ok": True}


@router.post("/auth/forgot-password")
async def forgot(data: Email, tasks: BackgroundTasks, s=Depends(db)):
    if not all(os.getenv(k) for k in ["SMTP_HOST", "SMTP_FROM", "PUBLIC_URL"]):
        raise HTTPException(
            503, "Password reset email is not configured on this server."
        )
    u = await UserRepository(s).by_email(data.email)
    if u and u.is_active:
        tasks.add_task(
            mail, u.email, os.environ["PUBLIC_URL"] + "/reset#" + token(u, "reset", 900)
        )
    return {"ok": True}


@router.post("/auth/reset-password")
async def reset(data: Reset, s=Depends(db)):
    u = await validate(s, data.token, "reset")
    await UserRepository(s).update(
        u,
        password_hash=await asyncio.to_thread(hasher.hash, data.password),
        version=u.version + 1,
    )
    await AuditRepository(s).log("password_changed", u.id)
    return {"ok": True}


@router.get("/users/me")
async def me(u=Depends(current)):
    return public(u)


@router.patch("/users/me")
async def change(data: Change, response: Response, u=Depends(current), s=Depends(db)):
    changes = {}
    if data.full_name:
        changes["full_name"] = data.full_name.strip()
    if data.password:
        await asyncio.to_thread(verify, u, data.current_password)
        changes.update(
            password_hash=await asyncio.to_thread(hasher.hash, data.password),
            version=u.version + 1,
        )
    u = await UserRepository(s).update(u, **changes)
    if data.password:
        await AuditRepository(s).log("password_changed", u.id)
    return issue(u, response)


def view(prefs):
    return dict(
        retain_audio=prefs.retain_audio,
        retain_reports=prefs.retain_reports,
        notifications=prefs.notifications.analysis_completed,
        notification_preferences=prefs.notifications,
        audio_retention_days=prefs.audio_retention_days,
        theme=prefs.theme,
        preferred_language=prefs.preferred_language,
    )


@router.get("/settings")
async def preferences(u=Depends(current), s=Depends(db)):
    return view(await SettingsRepository(s).get(u.id))


@router.patch("/settings")
async def update(data: Preferences, u=Depends(current), s=Depends(db)):
    return view(
        await SettingsRepository(s).update(
            u.id, data.model_dump(exclude_none=True, exclude_unset=True)
        )
    )
