import base64
import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from secrets import token_bytes, token_hex
from tempfile import NamedTemporaryFile
from time import time

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .auth import Admin, DB, confirm_password
from .models import AuditLog, AuthSession, Building, BuildingGrant, Company, LoginAttempt, Resident, Task, Unit, User, Vehicle, now
from .schemas import Restore
from .scope import Scoped, require_building
from .utils import audit, utc_iso

router = APIRouter(prefix="/backups", tags=["backup"])
OPERATIONS = tuple(model.__table__ for model in (Building, Unit, Resident, Vehicle, Task))
TABLES = (Company.__table__, User.__table__, *OPERATIONS, BuildingGrant.__table__)
HISTORY = AuditLog.__table__
FORMAT = "nonimake-backup-v1"
MAX_BYTES = 64 * 1024 * 1024
NAME = re.compile(r"(?:backup|tower|import|pre-restore)-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}\.nmb")


def load_key(directory: Path, backup_dir: Path) -> bytes:
    path = directory / "backup.key"
    if not path.exists() and any(backup_dir.glob("*.nmb")):
        raise RuntimeError("Thiếu data/backup.key trong thư mục đã có bản sao lưu.")
    try:
        file = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        key = path.read_bytes()
    else:
        key = token_bytes(32)
        with os.fdopen(file, "wb") as stream:
            stream.write(key)
            stream.flush()
            os.fsync(stream.fileno())
    if len(key) != 32:
        raise RuntimeError("Tệp data/backup.key không hợp lệ.")
    return key


def encode_date(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError("Unsupported backup column type")


def select_snapshot(table, building_id=None):
    statement = select(table).order_by(*table.primary_key.columns)
    if building_id is not None:
        if table is HISTORY:
            identity = select(Building.uid).where(Building.id == building_id).scalar_subquery()
            return statement.where(table.c.building_uid == identity)
        column = table.c.id if table is Building.__table__ else table.c.building_id
        statement = statement.where(column == building_id)
    return statement


def encode(db: Session, key: bytes, building_id=None) -> bytes:
    tables = OPERATIONS if building_id is not None else TABLES
    rows = {table.name: [dict(row) for row in db.execute(select_snapshot(table, building_id)).mappings()]
            for table in (*tables, HISTORY)}
    payload = json.dumps({"format": FORMAT, "building_id": building_id, "demo": db.get(Company, 1).demo, "tables": rows},
                         ensure_ascii=False, separators=(",", ":"), default=encode_date, allow_nan=False).encode()
    return Fernet(base64.urlsafe_b64encode(key)).encrypt(payload)


def decode(raw: bytes, key: bytes, demo_mode: bool) -> dict:
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Bản sao lưu vượt quá giới hạn 64 MB.")
    try:
        payload = Fernet(base64.urlsafe_b64encode(key)).decrypt(raw)
    except InvalidToken:
        raise HTTPException(422, "Không giải mã được bản sao lưu bằng khóa của cài đặt này.") from None
    try:
        content = json.loads(payload)
        if content.get("demo") is not demo_mode:
            raise HTTPException(422, "Bản sao DEMO và vận hành không thể dùng chung.")
        tables = content["tables"]
        building_id = content["building_id"]
        schema = (*(TABLES if building_id is None else OPERATIONS), HISTORY)
        if content["format"] != FORMAT or set(tables) != {table.name for table in schema}:
            raise ValueError("Backup version")
        for table in schema:
            if not isinstance(tables[table.name], list):
                raise ValueError("Backup rows")
            for row in tables[table.name]:
                if set(row) != set(table.c.keys()):
                    raise ValueError("Backup columns")
                for column in table.columns:
                    value = row[column.name]
                    if value is not None and column.type.python_type in (date, datetime):
                        row[column.name] = column.type.python_type.fromisoformat(value)
                if building_id is not None:
                    column = "id" if table is Building.__table__ else "building_id"
                    if row[column] != building_id:
                        raise ValueError("Out-of-scope row")
        if building_id is None:
            if not any(user["role"] == "admin" and user["active"] for user in tables["users"]):
                raise ValueError("Missing administrator")
            if [row["id"] for row in tables["company"]] != [1]:
                raise ValueError("Missing company")
        elif len(tables["buildings"]) != 1:
            raise ValueError("Missing building")
    except (TypeError, KeyError, AttributeError, ValueError, RecursionError):
        raise HTTPException(422, "Cấu trúc bản sao lưu không tương thích.") from None
    return content


def metadata(path: Path) -> dict:
    stat = path.stat()
    return {"filename": path.name, "bytes": stat.st_size, "created_at": utc_iso(datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)),
            "kind": "pre-restore" if path.name.startswith("pre-restore-") else path.name.split("-")[0]}


def backup_file(request: Request, filename: str) -> Path:
    if not NAME.fullmatch(filename):
        raise HTTPException(404, "Không tìm thấy bản sao lưu.")
    path = request.app.state.backup_dir / filename
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404, "Không tìm thấy bản sao lưu.")
    return path


def store_backup(directory: Path, raw: bytes, kind: str) -> Path:
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Bản sao lưu vượt quá giới hạn 64 MB.")
    filename = f"{kind}-{now():%Y%m%dT%H%M%SZ}-{token_hex(6)}.nmb"
    path = directory / filename
    temp = None
    try:
        with NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temp.rename(path)
    except OSError:
        raise HTTPException(507, "Không thể ghi bản sao lưu. Hãy kiểm tra dung lượng và quyền ghi.") from None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return path


def read_backup(path: Path) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Bản sao lưu vượt quá giới hạn 64 MB.")
    return raw


@router.get("")
def list_backups(request: Request, user: Admin, q: str = "", kind: str = ""):
    items = (metadata(path) for path in request.app.state.backup_dir.iterdir()
             if NAME.fullmatch(path.name) and not path.is_symlink() and path.is_file() and q[:100] in path.name)
    return sorted((item for item in items if not kind or kind == item["kind"]),
                  key=lambda item: item["created_at"], reverse=True)


@router.post("", status_code=201)
def create_backup(request: Request, db: DB, user: Admin, scope: Scoped,
                  building_id: int | None = Query(None, gt=0)):
    if building_id is not None:
        require_building(scope, building_id)
        if db.get(Building, building_id) is None:
            raise HTTPException(404, "Không tìm thấy tòa nhà.")
    path = store_backup(request.app.state.backup_dir, encode(db, request.app.state.backup_key, building_id),
                        "tower" if building_id is not None else "backup")
    audit(db, str(user.id), "backup", "backups", None, path.name, building_id=building_id)
    db.commit()
    return metadata(path)


@router.get("/{filename}/download")
def download_backup(filename: str, request: Request, user: Admin):
    raw = read_backup(backup_file(request, filename))
    return Response(raw, media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def save_import(request: Request, raw: bytes, actor: str):
    content = decode(raw, request.app.state.backup_key, request.app.state.demo_mode)
    path = store_backup(request.app.state.backup_dir, raw, "tower" if content["building_id"] is not None else "import")
    with request.app.state.session_factory() as db:
        audit(db, actor, "import", "backups", None, path.name)
        db.commit()
    return metadata(path)


@router.post("/import", status_code=201)
async def import_backup(request: Request, user: Admin):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Bản sao lưu vượt quá giới hạn 64 MB.")
        data.extend(chunk)
    return await run_in_threadpool(save_import, request, bytes(data), str(user.id))


def reconcile_sequence(db, table):
    if db.bind.dialect.name != "postgresql" or "id" not in table.c or table is Company.__table__:
        return
    maximum = db.scalar(select(func.max(table.c.id)))
    sequence = db.scalar(select(func.pg_get_serial_sequence(table.name, "id")))
    if sequence:
        current = db.scalar(select(func.pg_sequence_last_value(text("CAST(:sequence AS regclass)"))),
                            {"sequence": sequence})
        if maximum and maximum > (current or 0):
            db.execute(text("SELECT setval(CAST(:sequence AS regclass), :maximum)"),
                       {"sequence": sequence, "maximum": maximum})


def restore_tables(db, content):
    tables = content["tables"]
    building_id = content["building_id"]
    if building_id is None:
        db.execute(delete(AuthSession))
        db.execute(delete(LoginAttempt))
        for table in reversed(TABLES):
            db.execute(delete(table))
        replacements = TABLES
    else:
        children = OPERATIONS[1:]
        for table in reversed(children):
            db.execute(delete(table).where(table.c.building_id == building_id))
        row = tables["buildings"][0]
        db.execute(update(Building.__table__).where(Building.id == building_id).values(
            {name: value for name, value in row.items() if name != "id"}))
        replacements = children
    for table in replacements:
        if values := tables[table.name]:
            db.execute(insert(table), values)
        reconcile_sequence(db, table)
    events = tables[HISTORY.name]
    existing = set(db.scalars(select(HISTORY.c.event_key)))
    new = [{key: value for key, value in row.items() if key != "id"} for row in events
           if row["event_key"] not in existing]
    if new:
        db.execute(insert(HISTORY), new)


@router.post("/restore")
def restore_backup(payload: Restore, request: Request, db: DB, user: Admin):
    confirm_password(db, request, user, payload.password)
    path = backup_file(request, payload.filename)
    key = request.app.state.backup_key
    content = decode(read_backup(path), key, request.app.state.demo_mode)
    building_id = content["building_id"]
    if building_id is not None:
        current = db.get(Building, building_id)
        if current is None or current.uid != content["tables"]["buildings"][0]["uid"]:
            raise HTTPException(409, "Bản sao theo tòa cần khớp định danh của tòa nhà hiện có.")
        unit_ids = {row["id"] for row in content["tables"]["units"]}
        resident_ids = {row["id"] for row in content["tables"]["residents"]}
        if (any(row["unit_id"] not in unit_ids for row in content["tables"]["residents"])
                or any(row["resident_id"] not in resident_ids for row in content["tables"]["vehicles"])):
            raise HTTPException(422, "Bản sao lưu có quan hệ vượt ngoài phạm vi tòa.")
    safety_file = store_backup(request.app.state.backup_dir, encode(db, key, building_id), "pre-restore")
    actor = str(user.id)
    try:
        restore_tables(db, content)
        audit(db, actor, "restore", "backups", None, path.name, building_id=building_id)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(422, "Không thể phục hồi dữ liệu. Hãy kiểm tra phiên bản và định danh trong bản sao lưu.") from None
    return {"safety_backup": safety_file.name, "signed_out": building_id is None}


@router.get("/{filename}/inspect")
def inspect_backup(filename: str, request: Request, db: DB, user: Admin):
    path = backup_file(request, filename)
    payload = decode(read_backup(path), request.app.state.backup_key, request.app.state.demo_mode)
    tower = None
    if payload["building_id"] is not None:
        row = payload["tables"]["buildings"][0]
        existing = db.get(Building, payload["building_id"])
        tower = {"id": row["id"], "name": row["name"], "code": row["code"],
                 "matches": existing is not None and existing.uid == row["uid"]}
    return {"building": tower, "counts": {table.name: len(payload["tables"][table.name]) for table in OPERATIONS}}


@router.get("/status")
def automatic_status(request: Request, user: Admin):
    return {"hours": request.app.state.automatic_backup_hours, "error": request.app.state.automatic_backup_error}


def automatic_backup(app):
    with app.state.session_factory() as db:
        if db.get(Company, 1) is None:
            return
        last = max((path.stat().st_mtime for path in app.state.backup_dir.glob("backup-*.nmb")
                    if NAME.fullmatch(path.name) and not path.is_symlink() and path.is_file()), default=0)
        if time() - last < app.state.automatic_backup_hours * 3600:
            return
        path = store_backup(app.state.backup_dir, encode(db, app.state.backup_key), "backup")
        audit(db, "system", "backup", "backups", None, path.name)
        db.commit()
