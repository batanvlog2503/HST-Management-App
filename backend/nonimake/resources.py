from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import current_user, writer
from .database import get_db
from .models import Building, Resident, Task, Unit, User, Vehicle
from .scope import Scoped, require_building, sql_scope
from .schemas import BuildingIn, ResidentIn, TaskIn, UnitIn, VehicleIn
from .utils import audit, columns, fold, plate_key, today, utc_iso

DB = Annotated[Session, Depends(get_db)]
Read = Annotated[User, Depends(current_user)]
Write = Annotated[User, Depends(writer)]
RecordID = Annotated[int, Path(gt=0, le=2147483647)]
Version = Annotated[str | None, Header(alias="If-Unmodified-Since")]


@dataclass(frozen=True)
class Resource:
    model: type
    schema: type
    label: str
    search: tuple[str, ...]
    duplicate: str


RESOURCES = {
    "buildings": Resource(Building, BuildingIn, "name", ("code", "name", "address", "project", "zone", "group_name"), "Mã tòa nhà đã tồn tại."),
    "units": Resource(Unit, UnitIn, "code", ("code",), "Mã căn hộ đã tồn tại trong tòa nhà này."),
    "residents": Resource(Resident, ResidentIn, "name", ("code", "name", "phone", "email"), "Mã cư dân đã được sử dụng trong tòa nhà này."),
    "vehicles": Resource(Vehicle, VehicleIn, "plate", ("plate", "plate_key", "color"), "Biển số đã tồn tại."),
    "tasks": Resource(Task, TaskIn, "title", ("title", "assignee", "description"), "Không thể lưu công việc."),
}


def lookup(db: Session, model: type, key: int):
    record = db.get(model, key)
    if record is None:
        raise HTTPException(404, "Không tìm thấy bản ghi.")
    return record


def serialize(record):
    result = {key: value for key, value in columns(record, {"image"}).items()}
    if isinstance(record, Building):
        result["has_image"] = getattr(record, "has_image", False)
    result.pop("search_text")
    result.pop("plate_key", None)
    result.pop("uid", None)
    result["created_at"] = utc_iso(record.created_at)
    result["updated_at"] = utc_iso(record.updated_at)
    if isinstance(record, (Unit, Task)):
        result.update(building_name=record.building.name, building_code=record.building.code)
    if isinstance(record, Resident):
        result.update(unit_code=record.unit.code, building_id=record.unit.building_id,
                      building_name=record.unit.building.name, building_code=record.unit.building.code)
    if isinstance(record, Vehicle):
        result.update(resident_name=record.resident.name, unit_code=record.resident.unit.code,
                      building_id=record.resident.unit.building_id, building_name=record.resident.unit.building.name,
                      building_code=record.resident.unit.building.code)
    return result


def search_condition(model, query):
    match = model.search_text.contains(query, autoescape=True)
    if model in (Unit, Task):
        return or_(match, model.building.has(Building.search_text.contains(query, autoescape=True)))
    if model is Resident:
        return or_(match, Resident.unit.has(search_condition(Unit, query)))
    if model is Vehicle:
        return or_(match, Vehicle.resident.has(search_condition(Resident, query)))
    return match


def building_condition(model, building_id):
    return sql_scope(model, (building_id,))


def building_of(record):
    return record.id if isinstance(record, Building) else record.building_id


def audit_label(spec, row):
    if isinstance(row, Resident):
        return f"Cư dân #{row.id}"
    if isinstance(row, Vehicle):
        return f"Phương tiện #{row.id}"
    if isinstance(row, Task):
        return f"Công việc #{row.id}"
    return getattr(row, spec.label)


def validated_values(db, spec, payload, record, scope=None):
    data = payload.model_dump()
    model = spec.model
    if model is Building and record:
        top_floor = db.scalar(select(func.max(Unit.floor)).where(Unit.building_id == record.id))
        lower_floor = db.scalar(select(func.min(Unit.floor)).where(Unit.building_id == record.id))
        if top_floor is not None and (top_floor > data["floors"] or lower_floor < -data["basements"]):
            raise HTTPException(409, "Số tầng mới thấp hơn tầng của căn hộ đang được quản lý.")
    if model is Unit:
        building = lookup(db, Building, data["building_id"])
        if not -building.basements <= data["floor"] <= building.floors:
            raise HTTPException(422, "Tầng căn hộ nằm ngoài số tầng và tầng hầm của tòa nhà.")
        if record and data["status"] != "occupied":
            active = db.scalar(select(Resident.id).where(Resident.unit_id == record.id, Resident.status == "active").limit(1))
            if active is not None:
                raise HTTPException(409, "Căn hộ vẫn có cư dân đang ở.")
    if model is Resident:
        unit = lookup(db, Unit, data["unit_id"])
        data["building_id"] = unit.building_id
        require_building(scope, unit.building_id)
        if data["status"] == "active" and unit.status != "occupied":
            raise HTTPException(409, "Đặt căn hộ ở trạng thái Đang sử dụng trước khi ghi nhận cư dân đang ở.")
    if model is Vehicle:
        resident = lookup(db, Resident, data["resident_id"])
        data["building_id"] = resident.building_id
        data["plate_key"] = plate_key(data["plate"])
        if len(data["plate_key"]) < 2:
            raise HTTPException(422, "Biển số cần ít nhất hai chữ hoặc chữ số.")
    if model is Task:
        lookup(db, Building, data["building_id"])
        completed = record.completed_on if record else None
        data["completed_on"] = (completed or today()) if data["status"] == "done" else None
    if model is not Building:
        require_building(scope, data["building_id"])
        if record and record.building_id != data["building_id"]:
            raise HTTPException(409, "Không thể chuyển bản ghi sang tòa nhà khác.")
    data["search_text"] = fold(" ".join(str(data[key]) for key in spec.search if data.get(key)))
    return data


def save_record(db, spec, entity, payload, actor, record=None, scope=None):
    values = validated_values(db, spec, payload, record, scope)
    operation = "create" if record is None else "update"
    changes = {key for key, value in values.items() if record is None or getattr(record, key) != value}
    if record is None:
        record = spec.model(**values)
        db.add(record)
    else:
        for key in changes:
            setattr(record, key, values[key])
    try:
        db.flush()
        if changes:
            audit(db, actor, operation, entity, record.id, audit_label(spec, record), changes - {"search_text", "plate_key"}, building_of(record))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, spec.duplicate) from None
    db.expire(record)
    return serialize(record)


def check_version(record, version):
    if version is not None and version != utc_iso(record.updated_at):
        raise HTTPException(409, "Bản ghi đã thay đổi. Hãy tải lại trước khi lưu hoặc xóa.")


def make_router(entity: str, spec: Resource) -> APIRouter:
    router = APIRouter(prefix=f"/{entity}", tags=[entity])
    model = spec.model

    @router.get("")
    def list_records(
        db: DB, user: Read, scope: Scoped, q: str = Query("", max_length=120), status: str = Query("", max_length=30),
        kind: str = Query("", max_length=30), priority: str = Query("", max_length=20),
        building_id: int | None = Query(None, gt=0), page: int = Query(1, ge=1, le=100000),
        page_size: int = Query(20, ge=1, le=100),
        unit_id: int | None = Query(None, gt=0), resident_id: int | None = Query(None, gt=0),
    ):
        conditions = [sql_scope(model, scope)]
        for key, value in (("unit_id", unit_id), ("resident_id", resident_id)):
            if value and hasattr(model, key):
                conditions.append(getattr(model, key) == value)
        if query := fold(q):
            conditions.append(search_condition(model, query))
        if status == "overdue" and model is Task:
            conditions.extend((Task.status.in_(("open", "doing")), Task.due_date < today()))
        elif status:
            conditions.append(model.status == status)
        for field, value in (("kind", kind), ("priority", priority)):
            if value and hasattr(model, field):
                conditions.append(getattr(model, field) == value)
        if building_id is not None:
            conditions.append(building_condition(model, building_id))
        total = db.scalar(select(func.count()).select_from(model).where(*conditions))
        records = db.scalars(select(model).where(*conditions).order_by(model.id.desc())
                             .offset((page - 1) * page_size).limit(page_size))
        return {"items": [serialize(record) for record in records], "total": total, "page": page, "page_size": page_size}

    @router.get("/{record_id}")
    def get_record(record_id: RecordID, db: DB, user: Read, scope: Scoped):
        record = lookup(db, model, record_id)
        require_building(scope, building_of(record))
        return {**serialize(record), **({"image": record.image} if model is Building else {})}

    @router.post("", status_code=201)
    def create_record(payload: spec.schema, db: DB, user: Write, scope: Scoped):
        if model is Building and user.role != "admin":
            raise HTTPException(403, "Chỉ quản trị viên có thể thêm tòa nhà.")
        return save_record(db, spec, entity, payload, str(user.id), scope=scope)

    @router.put("/{record_id}")
    def update_record(record_id: RecordID, payload: spec.schema, db: DB, user: Write, scope: Scoped, version: Version = None):
        record = lookup(db, model, record_id)
        require_building(scope, building_of(record))
        check_version(record, version)
        return save_record(db, spec, entity, payload, str(user.id), record, scope)

    @router.delete("/{record_id}", status_code=204)
    def delete_record(record_id: RecordID, db: DB, user: Write, scope: Scoped, version: Version = None):
        record = lookup(db, model, record_id)
        require_building(scope, building_of(record))
        check_version(record, version)
        if model is Building and user.role != "admin":
            raise HTTPException(403, "Chỉ quản trị viên có thể xóa tòa nhà.")
        audit(db, str(user.id), "delete", entity, record_id, audit_label(spec, record), building_id=building_of(record))
        db.delete(record)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Bản ghi còn dữ liệu liên kết. Hãy chuyển hoặc xử lý các bản ghi liên kết trước.") from None
        return Response(status_code=204)

    return router
