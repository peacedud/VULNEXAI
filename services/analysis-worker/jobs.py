import sys, subprocess, tempfile, json, time, logging
from datetime import timedelta
from celery import Celery
from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import select, delete
from sqlalchemy.exc import OperationalError
from config import settings as cfg, cipher, ROOT
from db import tenant, service, owned, audit
from models import (
    Scan,
    Authorization,
    Artifact,
    Event,
    Finding,
    Evidence,
    Report,
    ReportFinding,
    Profile,
    SessionToken,
    ToolRun,
    Usage,
    Notification,
    now,
)
import scope, adviser

celery = Celery("vulnex", broker=cfg.redis_url)
celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=cfg.scan_timeout - 4,
    task_time_limit=cfg.scan_timeout,
    broker_transport_options={
        "max_retries": 1,
        "visibility_timeout": cfg.scan_timeout + 60,
    },
    beat_schedule={"cleanup": {"task": "jobs.cleanup", "schedule": 60.0}},
)
ACTIVE = ("Queued", "Running")


class Cancelled(Exception):
    pass


def lock(db, sid):
    s = db.scalar(
        owned(db, Scan)
        .where(Scan.id == sid)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not s or s.status not in ACTIVE:
        raise Cancelled()
    return s


def event(db, s, stage, message):
    s.stage = stage
    db.add(Event(owner_id=s.owner_id, scan_id=s.id, stage=stage, message=message))


def finish(db, s, status, msg):
    db.execute(delete(Artifact).where(Artifact.scan_id == s.id))
    s.finished_at = now()
    s.status = status
    event(db, s, status, msg)
    if db.get(Profile, s.owner_id).notifications:
        db.add(
            Notification(
                owner_id=s.owner_id, scan_id=s.id, message=f"{s.filename} · {status}"
            )
        )
    audit(db, "Analysis " + status.lower(), s.id)
    db.commit()


def fail(uid, sid, message):
    try:
        with tenant(uid) as db:
            s = lock(db, sid)
            finish(db, s, "Failed", message)
    except Cancelled:
        pass


def tool(db, s, name, start, status):
    db.add(
        ToolRun(
            owner_id=s.owner_id,
            scan_id=s.id,
            tool=name,
            status=status,
            duration_ms=round((time.monotonic() - start) * 1000),
        )
    )


def parse(s, raw):
    with tempfile.TemporaryDirectory(prefix="vx-") as temp:
        run = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                str(ROOT / "services/analysis-worker/parser.py"),
                s.filename,
                s.mode,
            ],
            cwd=temp,
            env={},
            input=raw,
            capture_output=True,
            timeout=12,
            check=True,
        )
        return json.loads(run.stdout)


def execute(uid, sid):
    with tenant(uid) as db:
        s = lock(db, sid)
        if s.status != "Queued":
            return
        s.started_at = now()
        s.status = "Running"
        scope.recheck(db, db.get(Authorization, s.authorization_id))
        event(db, s, "Authorization", "Offline review authorized. Scope rechecked.")
        event(db, s, "Inventory", "Starting isolated file inventory and SARIF import.")
        raw = cipher.decrypt(
            db.scalar(owned(db, Artifact).where(Artifact.scan_id == sid)).payload
        )
        db.commit()
        start = time.monotonic()
        try:
            out = parse(s, raw)
        except subprocess.CalledProcessError as ex:
            s = lock(db, sid)
            tool(db, s, "Offline parser", start, "Failed")
            finish(
                db,
                s,
                "Failed",
                "Input is invalid, unsupported or exceeds safe parsing limits."
                if ex.returncode == 3
                else "Parser isolation failed or a resource limit was reached.",
            )
            return
        finally:
            del raw
        s = lock(db, sid)
        summary = out["summary"]
        items = out["findings"]
        partial = bool(summary["errors"] or summary["skipped"])
        tool(db, s, "Offline parser", start, "Partial" if partial else "Completed")
        s.summary = summary
        event(
            db,
            s,
            "Inventory",
            f"{summary['files']} files inventoried, {summary['dependencies']} dependency declarations, {summary['skipped']} skipped.",
        )
        event(
            db,
            s,
            "Evidence",
            f"{len(items)} items after consolidation. {summary['duplicates']} duplicates removed.",
        )
        if s.use_ai and items:
            event(
                db, s, "AI review", "Requesting review checklists for up to 50 items."
            )
        db.commit()
        if s.use_ai and items:
            start = time.monotonic()
            tokens = None
            try:
                advice, tokens = adviser.consult(items[:50])
                for x, value in zip(items, advice):
                    x["advice"] = value
                status = "Partial" if len(items) > 50 else "Completed"
            except SoftTimeLimitExceeded:
                raise
            except Exception:
                status = "Failed"
            partial |= status != "Completed"
            s = lock(db, sid)
            tool(db, s, "Review guidance", start, status)
            db.add(
                Usage(
                    owner_id=uid,
                    scan_id=sid,
                    provider=cfg.ai_provider,
                    tokens=tokens,
                    status=status,
                )
            )
            event(
                db,
                s,
                "AI review",
                {
                    "Completed": "Guidance validated.",
                    "Failed": "Provider unavailable or output rejected. Review manually.",
                    "Partial": "Guidance limited to 50 items.",
                }[status],
            )
            db.commit()
        s = lock(db, sid)
        s.count = len(items)
        report = Report(
            owner_id=uid,
            scan_id=sid,
            researcher=db.get(Profile, uid).name,
            description=s.description,
        )
        db.add(report)
        db.flush()
        for item in items:
            evidence = item.pop("evidence")
            f = Finding(owner_id=uid, scan_id=sid, **item)
            db.add(f)
            db.flush()
            db.add(Evidence(owner_id=uid, finding_id=f.id, data=evidence))
            db.add(ReportFinding(owner_id=uid, report_id=report.id, finding_id=f.id))
        event(db, s, "Report", "Private report draft generated for human review.")
        finish(
            db,
            s,
            "Partial" if partial else "Completed",
            "Review skipped inputs or tool errors."
            if partial
            else "Offline processing finished.",
        )


@celery.task(autoretry_for=(OperationalError,), retry_backoff=True, max_retries=2)
def analyze(uid, sid):
    try:
        execute(uid, sid)
    except Cancelled:
        return
    except OperationalError:
        raise
    except Exception as exc:
        logging.error("analysis_failed scan=%s type=%s", sid, type(exc).__name__)
        fail(
            uid,
            sid,
            "Processing stopped. Check scope, limits and service availability.",
        )


@celery.task
def cleanup():
    with service() as db:
        stale = db.execute(
            select(Scan.owner_id, Scan.id).where(
                Scan.status.in_(ACTIVE),
                Scan.created_at < now() - timedelta(seconds=cfg.scan_timeout + 300),
            )
        ).all()
        db.execute(delete(SessionToken).where(SessionToken.expires < now()))
        for uid, days in db.execute(select(Profile.id, Profile.retention)):
            deadline = now() - timedelta(days=days)
            db.execute(
                delete(Scan).where(Scan.owner_id == uid, Scan.created_at < deadline)
            )
            db.execute(
                delete(Authorization).where(
                    Authorization.owner_id == uid, Authorization.created_at < deadline
                )
            )
        db.commit()
    for uid, sid in stale:
        fail(uid, sid, "Worker time limit or queue deadline exceeded.")
