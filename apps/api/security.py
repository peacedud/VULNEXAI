import hashlib, secrets
from datetime import timedelta
from uuid import UUID
import httpx
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from config import settings
from db import service, tenant, audit, owned
from models import Profile, SessionToken, now

router = APIRouter()
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe(24))
cookie = "vx_session"
secure = settings.app_url.startswith("https://")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Input):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class Register(Login):
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=12, max_length=128)
    terms: bool


class External(Input):
    token: str = Field(min_length=16, max_length=8192)
    terms: bool = False


class Preferences(Input):
    name: str = Field(min_length=1, max_length=80)
    notifications: bool
    retention: int = Field(ge=1, le=settings.data_retention_days)


def owner(req: Request):
    with service() as db:
        q = (
            select(Profile.id)
            .join(SessionToken, SessionToken.owner_id == Profile.id)
            .where(
                SessionToken.digest == digest(req.cookies.get(cookie, "")),
                SessionToken.expires > now(),
                ~Profile.disabled,
            )
        )
        uid = db.scalar(q)
        if not uid:
            raise HTTPException(401, "Please sign in again.")
        return uid


def userdb(uid=Depends(owner)):
    with tenant(uid) as db:
        yield db


def admin(uid=Depends(owner)):
    if uid != settings.admin_user_id:
        raise HTTPException(403, "Administrator access required.")
    with service() as db:
        db.info["owner"] = uid
        yield db


def get(db, model, id):
    result = db.scalar(owned(db, model).where(model.id == str(id)))
    if not result:
        raise HTTPException(404, "Record not found.")
    return result


def data(row):
    return {
        c.name: getattr(row, c.name)
        for c in row.__table__.columns
        if c.name not in {"owner_id", "password", "payload"}
    }


def profile(p):
    return {
        **data(p),
        "admin": p.id == settings.admin_user_id,
        "max_retention": settings.data_retention_days,
        "max_upload": settings.max_upload_size,
        "concurrency": settings.max_concurrent_scans,
        "timeout": settings.scan_timeout,
    }


def issue(db, p, response):
    if p.disabled:
        raise HTTPException(403, "Account disabled.")
    value = secrets.token_urlsafe(40)
    db.info["owner"] = p.id
    db.add(
        SessionToken(
            owner_id=p.id, digest=digest(value), expires=now() + timedelta(hours=8)
        )
    )
    audit(db, "Signed in")
    db.commit()
    response.set_cookie(
        cookie,
        value,
        secure=secure,
        httponly=True,
        samesite="lax",
        max_age=28800,
        path="/",
    )
    return profile(p)


def local():
    if settings.auth_mode != "local":
        raise HTTPException(403, "Use Supabase authentication.")


@router.get("/auth/config")
def auth_config():
    return {
        "mode": settings.auth_mode,
        "url": settings.supabase_url,
        "key": settings.supabase_anon_key if settings.auth_mode == "supabase" else "",
    }


@router.post("/auth/register", status_code=201)
def register(body: Register, response: Response):
    local()
    if not body.terms or not body.name.strip():
        raise HTTPException(400, "Enter your name and accept the terms.")
    with service() as db:
        p = Profile(
            email=body.email.lower(),
            name=body.name.strip(),
            password=hasher.hash(body.password),
            retention=settings.data_retention_days,
        )
        db.add(p)
        try:
            db.flush()
        except IntegrityError:
            raise HTTPException(409, "Unable to create account with this address.")
        return issue(db, p, response)


@router.post("/auth/login")
def login(body: Login, response: Response):
    local()
    with service() as db:
        p = db.scalar(select(Profile).where(Profile.email == body.email.lower()))
        try:
            hasher.verify(p.password if p and p.password else dummy, body.password)
        except VerificationError:
            raise HTTPException(401, "Invalid email or password.")
        if not p or not p.password:
            raise HTTPException(401, "Invalid email or password.")
        return issue(db, p, response)


@router.post("/auth/exchange")
def external(body: External, response: Response):
    if settings.auth_mode != "supabase":
        raise HTTPException(403, "Supabase is not configured.")
    try:
        res = httpx.get(
            settings.supabase_url.rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": settings.supabase_anon_key,
                "Authorization": "Bearer " + body.token,
            },
            timeout=8,
        )
        res.raise_for_status()
        u = res.json()
        uid = str(UUID(u["id"]))
    except (ValueError, KeyError, httpx.HTTPError):
        raise HTTPException(401, "Could not verify Supabase sign-in.")
    if not u.get("email_confirmed_at"):
        raise HTTPException(403, "Confirm your email first.")
    with service() as db:
        p = db.get(Profile, uid)
        if not p:
            if not body.terms:
                raise HTTPException(403, "Accept the terms on the registration screen.")
            p = Profile(
                id=uid,
                email=u["email"].lower(),
                name=str(
                    u.get("user_metadata", {}).get("name") or u["email"].split("@")[0]
                )[:80],
                retention=settings.data_retention_days,
            )
            db.add(p)
            db.flush()
        if p.password:
            raise HTTPException(403, "Account identity mismatch.")
        return issue(db, p, response)


@router.post("/auth/logout")
def logout(req: Request, response: Response, db=Depends(userdb)):
    db.execute(
        delete(SessionToken).where(SessionToken.digest == digest(req.cookies[cookie]))
    )
    audit(db, "Signed out")
    db.commit()
    response.delete_cookie(cookie, path="/")
    return {"ok": True}


@router.get("/me")
def me(db=Depends(userdb)):
    return profile(db.get(Profile, db.info["owner"]))


@router.patch("/me")
def update(body: Preferences, db=Depends(userdb)):
    p = db.get(Profile, db.info["owner"])
    if not body.name.strip():
        raise HTTPException(422, "Name is required.")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    audit(db, "Updated preferences")
    db.commit()
    return profile(p)


class Removal(Input):
    confirm: str


@router.delete("/me")
def remove(body: Removal, response: Response, db=Depends(userdb)):
    p = db.get(Profile, db.info["owner"])
    if body.confirm != p.email:
        raise HTTPException(400, "Type your email to confirm.")
    db.delete(p)
    db.commit()
    response.delete_cookie(cookie, path="/")
    return {"ok": True}
