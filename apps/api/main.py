from contextlib import asynccontextmanager
from uuid import UUID
import logging
import redis
from fastapi import FastAPI, APIRouter, Request, HTTPException, Depends
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from pydantic import Field
from config import settings
from db import service, owned, audit
from security import router as auth, userdb, Input, get, data
from models import Project, Authorization
import scope

cache = redis.Redis.from_url(
    settings.redis_url, socket_connect_timeout=2, socket_timeout=2
)


@asynccontextmanager
async def startup(app):
    with service() as db:
        scope.seed(db)
    yield


app = FastAPI(
    title="VULNEX AI",
    version="1.0",
    lifespan=startup,
    docs_url="/api/v1/docs",
    openapi_url="/api/v1/openapi.json",
    redoc_url=None,
)
api = APIRouter(prefix="/api/v1")
api.include_router(auth)


def error(code, msg):
    return JSONResponse(
        {"detail": msg, "status": code},
        status_code=code,
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(HTTPException)
async def handled(req, exc):
    return error(exc.status_code, exc.detail)


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    e = exc.errors()[0]
    return error(422, f"Invalid {e['loc'][-1]}. {e['msg'][:128]}")


@app.exception_handler(IntegrityError)
async def duplicate(req, exc):
    return error(409, "Record conflicts with existing data.")


@app.middleware("http")
async def protection(req: Request, call_next):
    write = req.method not in ("GET", "HEAD", "OPTIONS")
    if write:
        origin = req.headers.get("origin")
        if req.headers.get("x-vulnex") != "1" or (
            origin and origin not in (settings.app_url, settings.additional_origin)
        ):
            return error(403, "Invalid request origin or missing X-Vulnex header.")
        length = req.headers.get("content-length", "")
        limit = (
            settings.max_upload_size + 32768
            if req.url.path == "/api/v1/scans"
            else 65536
        )
        if not length.isdecimal() or int(length) > limit:
            return error(
                413, "Request exceeds the size limit or has no declared length."
            )
    if not req.url.path.endswith("/health"):
        who = req.client.host if req.client else "local"
        # The Next gateway replaces this header, and the API is private.
        if req.headers.get("x-vx-client"):
            who = req.headers["x-vx-client"][:64]
        group = (
            "auth"
            if write
            and "/auth/" in req.url.path
            and not req.url.path.endswith("logout")
            else "write"
            if write
            else "read"
        )
        try:
            n, _ = (
                cache.pipeline()
                .incr(f"rate:{group}:{who}")
                .expire(f"rate:{group}:{who}", 60, nx=True)
                .execute()
            )
        except redis.RedisError:
            return error(503, "Redis is unavailable.")
        if n > {"auth": 15, "write": 90, "read": 600}[group]:
            return error(429, "Rate limit reached. Try again in one minute.")
    try:
        response = await call_next(req)
    except Exception as exc:
        logging.error("request_error type=%s", type(exc).__name__)
        return error(500, "Request could not be completed.")
    response.headers["cache-control"] = "no-store"
    response.headers["x-content-type-options"] = "nosniff"
    return response


@api.get("/health")
def health():
    try:
        with service() as db:
            db.execute(text("SELECT 1"))
        cache.ping()
    except Exception:
        raise HTTPException(503, "PostgreSQL or Redis unavailable.")
    return {"status": "ok"}


class ProjectInput(Input):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=600)


@api.post("/projects", status_code=201)
def create(body: ProjectInput, db=Depends(userdb)):
    if not body.name.strip():
        raise HTTPException(422, "Project name is required.")
    p = Project(
        owner_id=db.info["owner"], name=body.name.strip(), description=body.description
    )
    db.add(p)
    db.flush()
    audit(db, "Created project", p.id)
    db.commit()
    return data(p)


def listing(db, model):
    return [
        data(x) for x in db.scalars(owned(db, model).order_by(model.created_at.desc()))
    ]


@api.get("/projects")
def projects(db=Depends(userdb)):
    return listing(db, Project)


@api.get("/projects/{id}")
def project(id: UUID, db=Depends(userdb)):
    return data(get(db, Project, id))


@api.patch("/projects/{id}")
def edit_project(id: UUID, body: ProjectInput, db=Depends(userdb)):
    p = get(db, Project, id)
    if not body.name.strip():
        raise HTTPException(422, "Name is required.")
    p.name = body.name.strip()
    p.description = body.description
    audit(db, "Updated project", p.id)
    db.commit()
    return data(p)


@api.delete("/projects/{id}")
def delete_project(id: UUID, db=Depends(userdb)):
    p = get(db, Project, id)
    audit(db, "Deleted project", p.id)
    db.delete(p)
    db.commit()
    return {"ok": True}


@api.post("/scope/validate")
def validate(body: scope.Scope, db=Depends(userdb)):
    return {
        "policy_id": scope.check(db, body),
        "allowed": True,
        "method": "Offline review",
    }


@api.post("/authorizations")
def authorize(body: scope.Scope, db=Depends(userdb)):
    record = scope.grant(db, body)
    audit(db, "Granted offline review", record.id)
    db.commit()
    return data(record)


@api.get("/authorizations")
def authorizations(db=Depends(userdb)):
    return listing(db, Authorization)


from analysis import router as analysis_routes

api.include_router(analysis_routes)
from programs import router as program_routes
from reporting import router as report_routes

api.include_router(program_routes)
api.include_router(report_routes)
app.include_router(api)
