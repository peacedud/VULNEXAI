import asyncio, json, re, hashlib
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, UploadFile, Form, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import Field, ValidationError
from sqlalchemy import select, func, update
from config import settings, cipher
from db import owned, audit, tenant
from security import userdb, owner, get, data, Input
from models import (
    Profile,
    Scan,
    Artifact,
    Event,
    ToolRun,
    Report,
    ReportFinding,
    Finding,
    Review,
    Evidence,
    Usage,
    Notification,
    now,
)
import adviser, scope, jobs

router = APIRouter()
STATES = [
    "Detected",
    "Under Review",
    "Evidence Supported",
    "Verified in Controlled Environment",
    "Requires Manual Verification",
    "False Positive",
    "Dismissed",
    "Resolved",
]


def scrub(value):
    return re.sub(
        r"(?i)(?:(?:bearer|token|key|secret|password)\s*[:= ]\s*\S+|(?:sk-|gh[pousr]_|AKIA)\S+|[\w+-]{28,})",
        "[redacted]",
        value,
    )


@router.post("/scans", status_code=202)
def create_scan(
    file: UploadFile,
    metadata: str = Form(),
    use_ai: bool = Form(False),
    description: str = Form("", max_length=600),
    db=Depends(userdb),
):
    try:
        body = scope.Scope.model_validate_json(metadata)
    except ValidationError:
        raise HTTPException(422, "Invalid scope or authorization fields.")
    uid = db.info["owner"]
    name = file.filename or ""
    if not scope.target_ok("File", name) or not re.search(
        r"(?i)(?:dockerfile|\.(?:zip|sarif|py|pyw|jsx?|tsx?|cjs|mjs|c|h|cpp|cc|cxx|hpp|java|php|html?|json|yaml|yml|xml|config|conf|ini|toml|properties|cfg|txt|lock|gradle|mod|sum|go|rs|css|rb|sql|md|rst|csv))$",
        name,
    ):
        raise HTTPException(
            422,
            "Choose a supported text file, ZIP or SARIF report with a plain filename.",
        )
    if body.mode == "File" and body.target != name:
        raise HTTPException(403, "Filename does not match authorized scope.")
    if body.mode == "Website" and not name.lower().endswith((".sarif", ".json")):
        raise HTTPException(422, "Website review requires an existing SARIF report.")
    if use_ai and not adviser.available():
        raise HTTPException(503, "AI provider is not configured.")
    raw = file.file.read(settings.max_upload_size + 1)
    if not raw or len(raw) > settings.max_upload_size:
        raise HTTPException(413, "Upload is empty or too large.")
    db.scalar(select(Profile).where(Profile.id == uid).with_for_update())
    count = db.scalar(
        select(func.count())
        .select_from(Scan)
        .where(Scan.owner_id == uid, Scan.status.in_(jobs.ACTIVE))
    )
    if count >= settings.max_concurrent_scans:
        raise HTTPException(429, "Concurrent analysis limit reached.")
    auth = scope.grant(db, body)
    s = Scan(
        owner_id=uid,
        project_id=auth.project_id,
        authorization_id=auth.id,
        target=auth.target,
        mode=auth.mode,
        description=scrub(description),
        filename=name,
        digest=hashlib.sha256(raw).hexdigest(),
        use_ai=use_ai,
    )
    db.add(s)
    db.flush()
    db.add(Artifact(owner_id=uid, scan_id=s.id, payload=cipher.encrypt(raw)))
    jobs.event(db, s, "Queued", "Authorization recorded. Waiting for worker.")
    audit(db, "Queued analysis", s.id)
    db.commit()
    try:
        jobs.analyze.apply_async(args=(uid, s.id), task_id=s.id, retry=False)
    except Exception:
        jobs.fail(uid, s.id, "Queue unavailable.")
        raise HTTPException(503, "Could not enqueue analysis.")
    return data(s)


def page(db, q, limit, offset):
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    return {
        "total": total,
        "items": [data(r) for r in db.scalars(q.limit(limit).offset(offset))],
    }


@router.get("/scans")
def scans(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db=Depends(userdb),
):
    result = page(db, owned(db, Scan).order_by(Scan.created_at.desc()), limit, offset)
    for row in result["items"]:
        row["report_id"] = db.scalar(
            select(Report.id).where(Report.scan_id == row["id"]).limit(1)
        )
        row.pop("summary")
    return result


@router.get("/scans/{id}")
def scan(id: UUID, db=Depends(userdb)):
    s = get(db, Scan, id)
    return {
        **data(s),
        "tools": [
            data(r)
            for r in db.scalars(owned(db, ToolRun).where(ToolRun.scan_id == s.id))
        ],
        "report_id": db.scalar(
            select(Report.id).where(Report.scan_id == s.id).limit(1)
        ),
        "verified": db.scalar(
            select(func.count())
            .select_from(Finding)
            .where(Finding.scan_id == s.id, Finding.state == STATES[3])
        ),
    }


@router.get("/scans/{id}/events")
def events(id: UUID, req: Request, uid=Depends(owner)):
    sid = str(id)
    with tenant(uid) as db:
        get(db, Scan, sid)

    async def stream():
        seen = set()
        for _ in range(600):
            if await req.is_disconnected():
                return
            with tenant(uid) as db:
                s = db.get(Scan, sid)
                if not s or s.owner_id != uid:
                    return
                items = [
                    data(e)
                    for e in db.scalars(
                        owned(db, Event)
                        .where(Event.scan_id == sid)
                        .order_by(Event.created_at)
                    )
                    if e.id not in seen
                ]
                status = s.status
            for item in items:
                seen.add(item["id"])
                yield (
                    "id: "
                    + item["id"]
                    + "\ndata: "
                    + json.dumps(item, default=str)
                    + "\n\n"
                )
            if status not in jobs.ACTIVE:
                yield "event: done\ndata: " + status + "\n\n"
                return
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@router.post("/scans/{id}/cancel")
def cancel(id: UUID, db=Depends(userdb)):
    get(db, Scan, id)
    try:
        s = jobs.lock(db, str(id))
    except jobs.Cancelled:
        raise HTTPException(409, "This analysis has already ended.")
    jobs.finish(
        db,
        s,
        "Cancelled",
        "User cancelled. Any in-flight parser output will be discarded.",
    )
    return data(s)


@router.get("/scans/{id}/findings")
def scan_findings(id: UUID, db=Depends(userdb)):
    s = get(db, Scan, id)
    return [
        data(f)
        for f in db.scalars(
            owned(db, Finding)
            .where(Finding.scan_id == s.id)
            .order_by(Finding.created_at)
        )
    ]


@router.get("/findings")
def findings(
    q: str = Query("", max_length=90),
    severity: str = "",
    state: str = "",
    sort: str = "created_at",
    asc: bool = False,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db=Depends(userdb),
):
    stmt = owned(db, Finding)
    if severity:
        stmt = stmt.where(Finding.severity == severity)
    if state:
        stmt = stmt.where(Finding.state == state)
    if q:
        stmt = stmt.where(
            (
                Finding.title
                + " "
                + Finding.component
                + " "
                + Finding.rule
                + " "
                + Finding.source
                + " "
                + Finding.cwe
                + " "
                + Finding.cve
            ).icontains(q, autoescape=True)
        )
    field = {
        "created_at": Finding.created_at,
        "title": Finding.title,
        "severity": Finding.severity,
        "component": Finding.component,
        "state": Finding.state,
    }.get(sort, Finding.created_at)
    return page(
        db, stmt.order_by(field if asc else field.desc(), Finding.id), limit, offset
    )


@router.get("/findings/{id}/evidence")
def evidence(id: UUID, db=Depends(userdb)):
    f = get(db, Finding, id)
    return db.scalar(owned(db, Evidence).where(Evidence.finding_id == f.id)).data


@router.get("/findings/{id}")
def finding(id: UUID, db=Depends(userdb)):
    f = get(db, Finding, id)
    return {
        **data(f),
        "evidence": evidence(id, db),
        "reviews": [
            data(r)
            for r in db.scalars(
                owned(db, Review)
                .where(Review.finding_id == f.id)
                .order_by(Review.created_at.desc())
            )
        ],
    }


class Decision(Input):
    state: str
    note: str = Field(max_length=1200)


@router.patch("/findings/{id}/review")
def review(id: UUID, body: Decision, db=Depends(userdb)):
    f = get(db, Finding, id)
    if body.state not in STATES or not body.note.strip():
        raise HTTPException(422, "Select a valid state and provide a review note.")
    if body.state == STATES[3] and len(body.note.strip()) < 30:
        raise HTTPException(
            422,
            "Describe your controlled verification evidence in at least 30 characters.",
        )
    f.state = body.state
    db.add(
        Review(
            owner_id=f.owner_id, finding_id=f.id, state=f.state, note=scrub(body.note)
        )
    )
    db.execute(
        update(Report)
        .where(
            Report.id.in_(
                select(ReportFinding.report_id).where(ReportFinding.finding_id == f.id)
            )
        )
        .values(reviewed=False, updated_at=now())
    )
    audit(db, "Reviewed finding", f.id)
    db.commit()
    return data(f)


@router.get("/usage")
def usage(db=Depends(userdb)):
    uid = db.info["owner"]

    def counts(model, field):
        return dict(
            db.execute(
                select(field, func.count()).where(model.owner_id == uid).group_by(field)
            ).all()
        )

    trend = func.date(Finding.created_at)
    return {
        "statuses": counts(Scan, Scan.status),
        "severity": counts(Finding, Finding.severity),
        "states": counts(Finding, Finding.state),
        "trend": [
            {"date": str(day), "items": n}
            for day, n in db.execute(
                select(trend, func.count())
                .where(Finding.owner_id == uid)
                .group_by(trend)
                .order_by(trend.desc())
                .limit(30)
            ).all()
        ][::-1],
        "ai": counts(Usage, Usage.status),
        "tokens": db.scalar(
            select(func.sum(Usage.tokens)).where(Usage.owner_id == uid)
        ),
        "notifications": [
            data(n)
            for n in db.scalars(
                owned(db, Notification)
                .order_by(Notification.created_at.desc())
                .limit(5)
            )
        ],
    }


@router.get("/tools/status")
def tools(db=Depends(userdb)):
    return {
        "provider": settings.ai_provider,
        "ai": adviser.available(),
        "inventory": "Offline source inventory",
        "import": "SARIF 2.1.0",
        "states": STATES,
    }
