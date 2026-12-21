from uuid import UUID
from datetime import timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, delete
from pydantic import Field
from security import data, admin, Input, profile
from db import service, audit
from models import Program, Policy, Profile, Audit, Scan, SessionToken, now
from config import settings
from jobs import celery
import scope, adviser

router = APIRouter()


def details(db, p):
    if not p:
        raise HTTPException(404, "Program not found.")
    versions = list(
        db.scalars(
            select(Policy)
            .where(Policy.program_id == p.id)
            .order_by(Policy.created_at.desc())
        )
    )
    return {
        **data(p),
        "current": bool(versions and versions[0].expires > now()),
        "versions": [
            {k: v for k, v in data(x).items() if k != "reviewer"} for x in versions
        ],
    }


@router.get("/programs")
def programs():
    with service() as db:
        return [
            details(db, p)
            for p in db.scalars(select(Program).order_by(Program.created_at))
        ]


@router.get("/programs/{id}")
@router.get("/programs/{id}/scope")
def program(id: UUID):
    with service() as db:
        return details(db, db.get(Program, str(id)))


class NewProgram(Input):
    name: str = Field(min_length=2, max_length=90)
    url: str
    description: str = Field(min_length=3, max_length=300)
    submission: str


@router.post("/admin/programs")
def add(body: NewProgram, db=Depends(admin)):
    if not all(scope.target_ok("Website", v) for v in [body.url, body.submission]):
        raise HTTPException(422, "Use official HTTPS URLs.")
    p = Program(**body.model_dump())
    db.add(p)
    audit(db, "Added program", p.name)
    db.commit()
    return data(p)


class Version(Input):
    source: str
    allowed: list[str] = Field(max_length=100)
    excluded: list[str] = Field(max_length=100)
    methods: list[Literal["Offline review"]]
    prohibited: list[str] = Field(max_length=50)
    disclosure: str = Field(min_length=5, max_length=2000)
    days: int = Field(ge=1, le=30)


@router.post("/admin/programs/{id}/policies")
def policy(id: UUID, body: Version, db=Depends(admin)):
    if (
        not db.get(Program, str(id))
        or not scope.target_ok("Website", body.source)
        or not all(scope.target_ok("Website", a) for a in body.allowed + body.excluded)
    ):
        raise HTTPException(
            422, "Use an official HTTPS reference and exact asset URLs."
        )
    p = Policy(
        **body.model_dump(exclude={"days"}),
        reviewer=db.info["owner"],
        expires=now() + timedelta(days=body.days),
        program_id=str(id),
    )
    db.add(p)
    audit(db, "Recorded policy version", str(id))
    db.commit()
    return data(p)


@router.get("/admin")
def dashboard(db=Depends(admin)):
    try:
        workers = celery.control.inspect(timeout=1).ping() or {}
        with celery.connection_for_read() as conn:
            queued = conn.default_channel.client.llen("celery")
    except Exception:
        workers = {}
        queued = None
    return {
        "workers": list(workers),
        "queued": queued,
        "provider": settings.ai_provider,
        "configured": adviser.available(),
        "users": [
            profile(p)
            for p in db.scalars(
                select(Profile).order_by(Profile.created_at.desc()).limit(200)
            )
        ],
        "statuses": dict(
            db.execute(select(Scan.status, func.count()).group_by(Scan.status)).all()
        ),
        "audit": [
            {**data(a), "actor": a.owner_id}
            for a in db.scalars(
                select(Audit).order_by(Audit.created_at.desc()).limit(100)
            )
        ],
    }


class Disable(Input):
    disabled: bool


@router.patch("/admin/users/{id}")
def disable(id: UUID, body: Disable, db=Depends(admin)):
    if str(id) == settings.admin_user_id:
        raise HTTPException(403, "Cannot disable yourself.")
    p = db.get(Profile, str(id))
    if not p:
        raise HTTPException(404, "User not found.")
    p.disabled = body.disabled
    db.execute(delete(SessionToken).where(SessionToken.owner_id == p.id))
    audit(db, "Disabled account" if p.disabled else "Enabled account", p.id)
    db.commit()
    return profile(p)
