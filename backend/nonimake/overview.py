from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, Response

from .scope import Scoped, require_building, sql_scope, user_buildings
from sqlalchemy import case, func, select

from .models import AuditLog, Building, Resident, Task, Unit, Vehicle
from .resources import DB, RESOURCES, Read, RecordID, building_condition, search_condition, serialize
from .utils import VIETNAM_TIME, columns, fold, today, utc_iso

router = APIRouter(tags=["overview"])


@router.get("/lookups/{entity}")
def lookups(entity: str, db: DB, user: Read, scope: Scoped, q: str = Query("", max_length=120),
            building_id: int | None = Query(None, gt=0), selected: int | None = Query(None, gt=0)):
    if entity not in ("buildings", "units", "residents"):
        raise HTTPException(404, "Không tìm thấy danh mục.")
    spec = RESOURCES[entity]
    model = spec.model
    query = select(model).where(sql_scope(model, scope))
    if phrase := fold(q):
        query = query.where(search_condition(model, phrase))
    if building_id:
        query = query.where(building_condition(model, building_id))
    items = list(db.scalars(query.order_by(getattr(model, spec.label), model.id).limit(50)))
    if selected and all(item.id != selected for item in items):
        record = db.scalar(select(model).where(model.id == selected, sql_scope(model, scope)))
        if record is not None:
            items.append(record)
    options = []
    for item in items:
        label = f"{item.code} · {item.name}" if model is Building else (
            f"{item.code} · {item.building.name}" if model is Unit else
            f"{item.name} · {item.unit.code} / {item.unit.building.code}")
        options.append({"id": item.id, "label": label})
    return options


@router.get("/search")
def search(db: DB, user: Read, scope: Scoped, q: str = Query("", max_length=120)):
    phrase = fold(q)
    if not phrase:
        return []
    matches = []
    for entity, spec in RESOURCES.items():
        model = spec.model
        records = db.scalars(select(model).where(sql_scope(model, scope), search_condition(model, phrase)).order_by(
            case((model.search_text.contains(phrase, autoescape=True), 0), else_=1), model.id.desc()).limit(5))
        for record in records:
            data = serialize(record)
            matches.append({"entity": entity, "id": record.id, "label": getattr(record, spec.label),
                            "context": data.get("building_name") or data.get("address")})
    return matches


@router.get("/units-map")
def units_map(db: DB, user: Read, scope: Scoped, building_id: int = Query(gt=0), floor: int | None = Query(None, ge=-20, le=200),
              page: int = Query(1, ge=1, le=100000)):
    require_building(scope, building_id)
    floors = list(db.scalars(select(Unit.floor).where(Unit.building_id == building_id).distinct().order_by(Unit.floor.desc())))
    selected = floor if floor is not None else (floors[0] if floors else None)
    condition = (Unit.building_id == building_id, Unit.floor == selected)
    total = db.scalar(select(func.count(Unit.id)).where(*condition))
    rooms = db.scalars(select(Unit).where(*condition).order_by(Unit.code).offset((page - 1) * 48).limit(48))
    return {"floors": floors, "floor": selected, "total": total, "items": [serialize(room) for room in rooms]}


def audit_row(record):
    return {**columns(record, {"event_key", "building_uid"}), "created_at": utc_iso(record.created_at)}


@router.get("/audit")
def audit_log(db: DB, user: Read, scope: Scoped, action: str = Query("", max_length=30), q: str = Query("", max_length=120),
              entity: str = Query("", max_length=30), page: int = Query(1, ge=1, le=100000)):
    filters = [] if scope is None else [AuditLog.building_uid.in_(select(Building.uid).where(Building.id.in_(scope)))]
    if action:
        filters.append(AuditLog.action == action)
    if entity:
        filters.append(AuditLog.entity == entity)
    if q.strip():
        filters.append(func.lower(AuditLog.label + " " + AuditLog.actor).contains(q.strip().lower(), autoescape=True))
    total = db.scalar(select(func.count(AuditLog.id)).where(*filters))
    rows = db.scalars(select(AuditLog).where(*filters).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).offset((page - 1) * 20).limit(20))
    return {"items": [audit_row(row) for row in rows], "total": total, "page": page, "page_size": 20}


@router.get("/dashboard")
def dashboard(db: DB, user: Read, scope: Scoped, building_id: int | None = Query(None, gt=0), days: int = Query(7)):
    if days not in (7, 14, 30):
        raise HTTPException(422, "Chọn 7, 14 hoặc 30 ngày.")
    current = today()
    start = current - timedelta(days=days - 1)

    def scoped(model, *criteria):
        filters = (*criteria, sql_scope(model, scope))
        return (*filters, building_condition(model, building_id)) if building_id else filters

    def count(model, *criteria):
        return db.scalar(select(func.count(model.id)).where(*scoped(model, *criteria)))

    unit_counts = dict(db.execute(select(Unit.status, func.count(Unit.id)).where(*scoped(Unit)).group_by(Unit.status)).all())
    task_counts = dict(db.execute(select(Task.status, func.count(Task.id)).where(*scoped(Task)).group_by(Task.status)).all())
    overdue = (Task.status.in_(("open", "doing")), Task.due_date < current)
    upcoming = db.scalars(select(Task).where(*scoped(Task, Task.status.in_(("open", "doing"))))
                          .order_by(Task.due_date, case((Task.priority == "high", 0), (Task.priority == "normal", 1), else_=2),
                                    Task.id).limit(5))
    start_utc = datetime.combine(start, time(), VIETNAM_TIME).astimezone(timezone.utc).replace(tzinfo=None)
    series = {(start + timedelta(days=offset)): {"created": 0, "completed": 0} for offset in range(days)}
    for instant in db.scalars(select(Task.created_at).where(*scoped(Task, Task.created_at >= start_utc))):
        day = instant.replace(tzinfo=timezone.utc).astimezone(VIETNAM_TIME).date()
        if day in series:
            series[day]["created"] += 1
    for day, amount in db.execute(select(Task.completed_on, func.count(Task.id)).where(
            *scoped(Task, Task.completed_on.between(start, current))).group_by(Task.completed_on)):
        series[day]["completed"] = amount

    portfolio = list(db.execute(select(Building, Building.image.is_not(None)).where(*scoped(Building)).order_by(Building.code)))

    def per_building(model, *criteria):
        return dict(db.execute(select(model.building_id, func.count(model.id)).where(
            *scoped(model, *criteria)).group_by(model.building_id)).all())

    unit_totals = per_building(Unit)
    occupied_totals = per_building(Unit, Unit.status == "occupied")
    people_totals = per_building(Resident, Resident.status == "active")
    vehicle_totals = per_building(Vehicle, Vehicle.status == "active")
    overdue_totals = per_building(Task, *overdue)
    open_totals = per_building(Task, Task.status.in_(("open", "doing")))
    recent = dict(db.execute(select(AuditLog.building_uid, func.max(AuditLog.created_at)).where(
        AuditLog.building_uid.in_([building.uid for building, _ in portfolio])).group_by(AuditLog.building_uid)).all())

    return {
        "date": current,
        "portfolio": [{**serialize(building), "has_image": has_image, "units": unit_totals.get(building.id, 0),
                       "occupied": occupied_totals.get(building.id, 0), "residents": people_totals.get(building.id, 0),
                       "vehicles": vehicle_totals.get(building.id, 0), "overdue": overdue_totals.get(building.id, 0),
                       "open": open_totals.get(building.id, 0),
                       "last_update": utc_iso(max(recent.get(building.uid, building.updated_at), building.updated_at))}
                      for building, has_image in portfolio],
        "buildings": count(Building),
        "buildings_active": count(Building, Building.status == "active"),
        "unit_counts": unit_counts,
        "residents": count(Resident, Resident.status == "active"),
        "vehicles": count(Vehicle, Vehicle.status == "active"),
        "task_counts": task_counts,
        "overdue": count(Task, *overdue),
        "upcoming": [serialize(task) for task in upcoming],
        "series": [{"date": day, **values} for day, values in series.items()],
    }


@router.get("/portfolio")
def portfolio_list(db: DB, user: Read):
    rows = db.execute(select(Building.id, Building.name, Building.code, Building.project, Building.zone, Building.group_name)
                      .where(sql_scope(Building, user_buildings(db, user))).order_by(Building.code)).mappings()
    return [dict(row) for row in rows]


@router.get("/building-image/{building_id}")
def building_image(building_id: RecordID, db: DB, user: Read):
    import base64

    require_building(user_buildings(db, user), building_id)
    image = db.scalar(select(Building.image).where(Building.id == building_id))
    if not image:
        raise HTTPException(404, "Tòa nhà chưa có hình ảnh.")
    mime, content = image.removeprefix("data:").split(";base64,", 1)
    return Response(base64.b64decode(content), media_type=mime)


@router.get("/alerts")
def alerts(db: DB, user: Read, scope: Scoped):
    overdue = db.scalar(select(func.count(Task.id)).where(
        sql_scope(Task, scope), Task.status.in_(("open", "doing")), Task.due_date < today()))
    return {"overdue": overdue}
