import hashlib
from collections import Counter
from typing import Literal
from uuid import UUID
from sqlalchemy import select, delete
from fastapi import APIRouter, HTTPException, Depends, Response, Query
from pydantic import Field
from db import owned, audit
from models import (
    Report,
    ReportFinding,
    Scan,
    Project,
    Authorization,
    Policy,
    Finding,
    Evidence,
    Review,
    Export,
    ToolRun,
    now,
)
from security import data, get, userdb, Input
from analysis import scrub, page
from render import format_report, MIME

router = APIRouter()


def document(db, r):
    s = get(db, Scan, r.scan_id)
    a = get(db, Authorization, s.authorization_id)
    policy = db.get(Policy, a.policy_id) if a.policy_id else None
    items = []
    rows = db.execute(
        select(Finding, Evidence)
        .join(ReportFinding, ReportFinding.finding_id == Finding.id)
        .join(Evidence, Evidence.finding_id == Finding.id)
        .where(ReportFinding.report_id == r.id, Finding.scan_id == s.id)
        .order_by(Finding.created_at)
    ).all()
    notes = dict(
        db.execute(
            select(Review.finding_id, Review.note)
            .join(ReportFinding, Review.finding_id == ReportFinding.finding_id)
            .where(ReportFinding.report_id == r.id)
            .order_by(Review.created_at)
        ).all()
    )
    for f, e in rows:
        value = data(f)
        for key in ("fingerprint", "created_at", "scan_id"):
            value.pop(key)
        if r.redacted:
            value.update(component="Redacted", line=None, evidence=None, review="")
        else:
            value.update(evidence=e.data, review=notes.get(f.id, ""))
        items.append(value)
    tools = db.scalars(owned(db, ToolRun).where(ToolRun.scan_id == s.id))
    summary = s.summary
    verified = sum(f["state"] == "Verified in Controlled Environment" for f in items)
    return dict(
        assessment=s.id,
        researcher=r.researcher,
        description=r.description,
        date=s.created_at.date().isoformat(),
        target="Redacted" if r.redacted else s.target,
        project=get(db, Project, s.project_id).name,
        reviewed=r.reviewed,
        status=s.status,
        summary=f"{len(items)} of {s.count} findings selected. {verified} marked as verified by the reviewer.",
        scope=f"Offline {s.mode.lower()} review. {a.declaration} Recorded {a.created_at.date()}."
        + ((" Disclosure terms. " + policy.disclosure) if policy else ""),
        method="Uploaded file inventory, dependency declarations and existing SARIF records. Duplicates grouped by tool, rule and location.",
        coverage=f"{summary['files']} files, {summary['dependencies']} dependency declarations, {summary['reports']} report inputs, {summary['skipped']} skipped entries. "
        + " ".join(summary["errors"]),
        severity=dict(Counter(f["severity"] for f in items)),
        findings=items,
        tools=", ".join(t.tool + " / " + t.status for t in tools),
        limitations="No remote access or execution. Only the first SARIF location is indexed. Matching a location does not prove impact. Tool ratings require review.",
        references=policy.source
        if policy
        else "SARIF 2.1.0  /  https://docs.oasis-open.org/sarif/sarif/v2.1.0/",
        conclusion="Check scope and supporting records before any disclosure. This assessment cannot establish the absence of other issues.",
    )


class Draft(Input):
    researcher: str = Field(max_length=100)
    description: str = Field(max_length=2500)
    redacted: bool = True
    findings: list[UUID] = Field(max_length=500)
    reviewed: bool = False


class New(Draft):
    scan_id: UUID


class Format(Input):
    format: Literal["pdf", "md", "csv", "json", "sarif"]


def save(db, r, b):
    ids = set(map(str, b.findings))
    valid = set(
        db.scalars(
            select(Finding.id).where(
                Finding.scan_id == r.scan_id, Finding.owner_id == db.info["owner"]
            )
        )
    )
    if not ids <= valid:
        raise HTTPException(422, "Select findings from this assessment.")
    db.execute(delete(ReportFinding).where(ReportFinding.report_id == r.id))
    for uid in ids:
        db.add(ReportFinding(owner_id=r.owner_id, report_id=r.id, finding_id=uid))
    r.redacted = b.redacted
    r.description = scrub(b.description)
    r.researcher = scrub(b.researcher)
    r.reviewed = b.reviewed
    r.updated_at = now()
    audit(db, "Reviewed report" if r.reviewed else "Saved draft", r.id)
    db.commit()
    return data(r)


@router.post("/reports")
def create(b: New, db=Depends(userdb)):
    s = get(db, Scan, b.scan_id)
    if s.status not in ("Partial", "Completed"):
        raise HTTPException(422, "Analysis is incomplete.")
    r = Report(owner_id=s.owner_id, scan_id=s.id)
    db.add(r)
    db.flush()
    return save(db, r, b)


@router.get("/reports")
def reports(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db=Depends(userdb),
):
    result = page(
        db, owned(db, Report).order_by(Report.updated_at.desc()), limit, offset
    )
    for r in result["items"]:
        r["target"] = get(db, Scan, r["scan_id"]).target
    return result


@router.get("/reports/{id}")
def report(id: UUID, db=Depends(userdb)):
    r = get(db, Report, id)
    return {**data(r), "preview": document(db, r)}


@router.patch("/reports/{id}")
def patch(id: UUID, b: Draft, db=Depends(userdb)):
    return save(db, get(db, Report, id), b)


@router.post("/reports/{id}/export")
def export(id: UUID, b: Format, db=Depends(userdb)):
    r = get(db, Report, id)
    raw = format_report(document(db, r), b.format)
    db.add(
        Export(
            owner_id=r.owner_id,
            report_id=r.id,
            format=b.format,
            digest=hashlib.sha256(raw).hexdigest(),
        )
    )
    audit(db, "Exported " + b.format, r.id)
    db.commit()
    return Response(
        raw,
        media_type=MIME[b.format],
        headers={
            "Content-Disposition": f'attachment; filename="vulnex-{r.id[:8]}.{b.format}"'
        },
    )
