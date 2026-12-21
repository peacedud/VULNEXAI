from sqlalchemy import create_engine, event, text, select
from sqlalchemy.orm import Session, sessionmaker
from models import Audit
from config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, hide_parameters=True)
DB = sessionmaker(engine, expire_on_commit=False)


@event.listens_for(Session, "after_begin")
def set_security_context(session, transaction, connection):
    if connection.dialect.name == "postgresql":
        connection.execute(
            text(
                "SELECT set_config('vx.owner',:owner,true), set_config('vx.service',:service,true)"
            ),
            {
                "owner": session.info.get("owner", ""),
                "service": "yes" if session.info.get("service") else "no",
            },
        )
    elif connection.dialect.name == "sqlite":
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")


def service():
    return DB(info={"service": True})


def tenant(owner):
    return DB(info={"owner": owner})


def owned(db, model):
    return select(model).where(model.owner_id == db.info["owner"])


def audit(db, action, subject=""):
    db.add(Audit(owner_id=db.info["owner"], action=action, subject=subject))
