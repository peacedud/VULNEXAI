from datetime import timedelta
import re
from urllib.parse import urlsplit
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from fastapi import HTTPException
from sqlalchemy import select
from models import Program, Policy, Project, Authorization, now
from db import owned

DIRECTORY = [
    (
        "Meta Bug Bounty",
        "https://bugbounty.meta.com/",
        "Meta's vulnerability disclosure program.",
        ["Facebook", "Instagram", "WhatsApp", "Messenger", "Meta AI", "Meta Quest"],
    ),
    (
        "Google Bug Hunters",
        "https://bughunters.google.com/",
        "Google vulnerability reward programs.",
        [],
    ),
    (
        "Microsoft Bug Bounty",
        "https://www.microsoft.com/en-us/msrc/bounty",
        "Microsoft Security Response Center.",
        [],
    ),
    (
        "Apple Security Bounty",
        "https://security.apple.com/bounty/",
        "Apple security research and disclosure.",
        [],
    ),
    (
        "HackerOne",
        "https://hackerone.com/directory/programs",
        "Directory of independent programs with separate policies.",
        [],
    ),
    (
        "Bugcrowd",
        "https://bugcrowd.com/engagements",
        "Directory of individual engagements.",
        [],
    ),
    (
        "Intigriti",
        "https://www.intigriti.com/programs",
        "Independent security program directory.",
        [],
    ),
]


def seed(db):
    for name, url, desc, categories in DIRECTORY:
        if not db.scalar(select(Program).where(Program.name == name)):
            db.add(
                Program(
                    name=name,
                    url=url,
                    description=desc,
                    categories=categories,
                    submission=url,
                )
            )
    db.commit()


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    project_id: UUID
    target: str = Field(min_length=1, max_length=240)
    mode: Literal["File", "Repository", "Website"]
    program_id: UUID | None = None
    authorized: bool


def target_ok(mode, value):
    if mode == "File":
        return (
            bool(re.fullmatch(r"[\w][\w. ()+-]{0,179}|\.[\w.-]{1,80}", value))
            and ".." not in value
        )
    if (
        not re.fullmatch(r"https://[a-z0-9.-]+(?:/[a-zA-Z0-9_./-]*)?", value)
        or ".." in value
    ):
        return False
    url = urlsplit(value)
    host = url.hostname or ""
    if not re.fullmatch(
        r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,24}", host
    ) or host.split(".")[-1] in {
        "local",
        "localhost",
        "internal",
        "lan",
        "home",
        "arpa",
    }:
        return False
    if mode == "Repository":
        return (
            host in {"github.com", "gitlab.com", "bitbucket.org"}
            and len(url.path.strip("/").split("/")) >= 2
        )
    return True


def latest(db, pid):
    return db.scalar(
        select(Policy)
        .where(Policy.program_id == pid)
        .order_by(Policy.created_at.desc())
    )


def check(db, s):
    if not db.scalar(owned(db, Project).where(Project.id == str(s.project_id))):
        raise HTTPException(404, "Project not found")
    if not s.authorized or not target_ok(s.mode, s.target):
        raise HTTPException(
            403,
            "Declare authorization and use a valid exact reference without credentials, queries or fragments.",
        )
    if s.program_id:
        p = latest(db, str(s.program_id))
        if (
            not p
            or p.expires <= now()
            or s.target not in p.allowed
            or s.target in p.excluded
            or "Offline review" not in p.methods
            or "Offline review" in p.prohibited
        ):
            raise HTTPException(
                403, "No current policy permits offline review of this exact asset."
            )
        return p.id


def grant(db, s):
    policy = check(db, s)
    auth = Authorization(
        owner_id=db.info["owner"],
        project_id=str(s.project_id),
        mode=s.mode,
        target=s.target,
        program_id=str(s.program_id) if s.program_id else None,
        policy_id=policy,
        expires=now() + timedelta(hours=1),
        declaration="I am authorized to process this material and any associated evidence offline.",
    )
    db.add(auth)
    db.flush()
    return auth


def recheck(db, auth):
    if (
        not auth
        or auth.expires <= now()
        or check(
            db,
            Scope(
                project_id=auth.project_id,
                target=auth.target,
                mode=auth.mode,
                program_id=auth.program_id,
                authorized=True,
            ),
        )
        != auth.policy_id
    ):
        raise HTTPException(403, "Authorization expired or policy changed.")
