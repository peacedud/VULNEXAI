import uuid
from datetime import datetime, timezone
import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as col


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: sa.DateTime(timezone=True),
        dict: sa.JSON,
        list: sa.JSON,
    }
    id: Mapped[str] = col(
        sa.Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    created_at: Mapped[datetime] = col(default=now, index=True)


def fk(table, **kw):
    return col(
        sa.Uuid(as_uuid=False),
        sa.ForeignKey(table + ".id", ondelete="CASCADE"),
        index=True,
        **kw,
    )


class Owned:
    owner_id: Mapped[str] = fk("profiles")


class Profile(Base):
    __tablename__ = "profiles"
    email: Mapped[str] = col(unique=True)
    password: Mapped[str | None]
    name: Mapped[str]
    terms_at: Mapped[datetime] = col(default=now)
    notifications: Mapped[bool] = col(default=True)
    retention: Mapped[int]
    disabled: Mapped[bool] = col(default=False)


class SessionToken(Owned, Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = col(unique=True)
    expires: Mapped[datetime]


class Project(Owned, Base):
    __tablename__ = "projects"
    name: Mapped[str]
    description: Mapped[str] = col(default="")
    __table_args__ = (sa.UniqueConstraint("owner_id", "name"),)


class Program(Base):
    __tablename__ = "bounty_programs"
    name: Mapped[str] = col(unique=True)
    url: Mapped[str]
    description: Mapped[str]
    categories: Mapped[list] = col(default=list)
    submission: Mapped[str]


class Policy(Base):
    __tablename__ = "policy_versions"
    program_id: Mapped[str] = fk("bounty_programs")
    source: Mapped[str]
    reviewer: Mapped[str]
    allowed: Mapped[list]
    excluded: Mapped[list]
    methods: Mapped[list]
    prohibited: Mapped[list]
    disclosure: Mapped[str]
    expires: Mapped[datetime]


class Authorization(Owned, Base):
    __tablename__ = "authorization_records"
    project_id: Mapped[str] = fk("projects")
    mode: Mapped[str]
    target: Mapped[str]
    program_id: Mapped[str | None] = fk("bounty_programs", nullable=True)
    policy_id: Mapped[str | None] = fk("policy_versions", nullable=True)
    expires: Mapped[datetime]
    declaration: Mapped[str]


class Scan(Owned, Base):
    __tablename__ = "scans"
    project_id: Mapped[str] = fk("projects")
    authorization_id: Mapped[str] = fk("authorization_records")
    target: Mapped[str]
    mode: Mapped[str]
    description: Mapped[str]
    status: Mapped[str] = col(default="Queued", index=True)
    stage: Mapped[str] = col(default="Queued")
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    filename: Mapped[str]
    digest: Mapped[str]
    summary: Mapped[dict] = col(default=dict)
    use_ai: Mapped[bool]
    count: Mapped[int] = col(default=0)
    __table_args__ = (
        sa.CheckConstraint(
            "status in ('Queued','Running','Completed','Partial','Cancelled','Failed')"
        ),
    )


class OnScan(Owned):
    scan_id: Mapped[str] = fk("scans")


class Artifact(OnScan, Base):
    __tablename__ = "analysis_artifacts"
    payload: Mapped[bytes]


class Event(OnScan, Base):
    __tablename__ = "scan_events"
    stage: Mapped[str]
    message: Mapped[str]


class ToolRun(OnScan, Base):
    __tablename__ = "tool_runs"
    tool: Mapped[str]
    status: Mapped[str]
    duration_ms: Mapped[int]


class Finding(OnScan, Base):
    __tablename__ = "findings"
    fingerprint: Mapped[str] = col(index=True)
    rule: Mapped[str]
    title: Mapped[str]
    severity: Mapped[str] = col(index=True)
    justification: Mapped[str]
    component: Mapped[str]
    line: Mapped[int | None]
    source: Mapped[str]
    cwe: Mapped[str]
    cve: Mapped[str]
    confidence: Mapped[str]
    state: Mapped[str]
    recommendation: Mapped[str]
    impact: Mapped[str]
    advice: Mapped[str] = col(default="")
    __table_args__ = (sa.UniqueConstraint("scan_id", "fingerprint"),)


class Evidence(Owned, Base):
    __tablename__ = "finding_evidence"
    finding_id: Mapped[str] = fk("findings")
    data: Mapped[dict]


class Review(Owned, Base):
    __tablename__ = "finding_reviews"
    finding_id: Mapped[str] = fk("findings")
    state: Mapped[str]
    note: Mapped[str]


class Report(OnScan, Base):
    __tablename__ = "reports"
    researcher: Mapped[str] = col(default="")
    description: Mapped[str] = col(default="")
    redacted: Mapped[bool] = col(default=True)
    reviewed: Mapped[bool] = col(default=False)
    updated_at: Mapped[datetime] = col(default=now)


class ReportFinding(Owned, Base):
    __tablename__ = "report_findings"
    report_id: Mapped[str] = fk("reports")
    finding_id: Mapped[str] = fk("findings")
    __table_args__ = (sa.UniqueConstraint("report_id", "finding_id"),)


class Export(Owned, Base):
    __tablename__ = "report_exports"
    report_id: Mapped[str] = fk("reports")
    format: Mapped[str]
    digest: Mapped[str]


class Usage(OnScan, Base):
    __tablename__ = "ai_usage_records"
    provider: Mapped[str]
    tokens: Mapped[int | None]
    status: Mapped[str]


class Audit(Owned, Base):
    __tablename__ = "audit_logs"
    action: Mapped[str]
    subject: Mapped[str]


class Notification(OnScan, Base):
    __tablename__ = "notifications"
    message: Mapped[str]
    seen: Mapped[bool] = col(default=False)
