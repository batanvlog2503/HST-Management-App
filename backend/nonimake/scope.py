from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select, true

from .auth import DB, Read
from .models import BuildingGrant

Scope = tuple[int, ...] | None


def user_buildings(db, user) -> Scope:
    if user.role == "admin":
        return None
    return tuple(db.scalars(select(BuildingGrant.building_id).where(BuildingGrant.user_id == user.id)
                            .order_by(BuildingGrant.building_id)))


def working_scope(request: Request, db: DB, user: Read) -> Scope:
    allowed = user_buildings(db, user)
    raw = request.headers.get("x-building-scope")
    if not raw:
        return allowed
    if len(raw) > 4096:
        raise HTTPException(422, "Phạm vi tòa nhà quá lớn.")
    parts = raw.split(",")
    if any(not part.isascii() or not part.isdecimal() or len(part) > 10 or not 0 < int(part) <= 2147483647
           for part in parts):
        raise HTTPException(422, "Phạm vi tòa nhà không hợp lệ.")
    selected = tuple(dict.fromkeys(int(part) for part in parts))
    if allowed is not None and not set(selected).issubset(allowed):
        raise HTTPException(403, "Tài khoản chưa được cấp quyền truy cập một hoặc nhiều tòa đã chọn.")
    return selected


Scoped = Annotated[Scope, Depends(working_scope)]


def building_column(model):
    return model.id if model.__tablename__ == "buildings" else model.building_id


def sql_scope(model, scope: Scope):
    return true() if scope is None else building_column(model).in_(scope)


def require_building(scope: Scope, building_id: int):
    if scope is not None and building_id not in scope:
        raise HTTPException(404, "Không tìm thấy bản ghi trong phạm vi tòa nhà đang chọn.")
