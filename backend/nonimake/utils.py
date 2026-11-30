import re
from datetime import datetime, timedelta, timezone
from unicodedata import combining, normalize

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from .models import AuditLog, Building

VIETNAM_TIME = timezone(timedelta(hours=7))


def today():
    return datetime.now(VIETNAM_TIME).date()


def fold(value: str) -> str:
    lower = value.casefold().replace("đ", "d")
    return " ".join("".join(c for c in normalize("NFKD", lower) if not combining(c)).split())


def plate_key(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value)


def utc_iso(value: datetime) -> str:
    return value.replace(tzinfo=timezone.utc).isoformat()


def columns(record, exclude=()) -> dict:
    return {field.key: getattr(record, field.key) for field in inspect(type(record)).column_attrs if field.key not in exclude}


def audit(db: Session, actor: str, action: str, entity: str, record_id: int | None,
          label: str, fields=(), building_id=None) -> None:
    building = db.get(Building, building_id) if building_id is not None else None
    db.add(AuditLog(actor=actor, action=action, entity=entity, record_id=record_id,
                    building_id=building_id, building_uid=building.uid if building else None,
                    label=label, fields=",".join(sorted(fields))))
