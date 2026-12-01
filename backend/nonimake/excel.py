from datetime import datetime
from io import BytesIO
from typing import Annotated
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, HTTPException, Query, Request, Response
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from .models import Building, Resident, Task, Unit
from .resources import DB, RESOURCES, Read, Write, validated_values
from .scope import Scoped, require_building, sql_scope
from .utils import audit, fold

router = APIRouter(prefix="/excel", tags=["excel"])
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_FILE = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 2000
MAX_EXPORT_ROWS = 20000
SPECS = {
    "units": (("code", "Mã căn hộ"), ("floor", "Tầng"), ("section", "Đơn nguyên"),
              ("area", "Diện tích m²"), ("status", "Trạng thái")),
    "residents": (("code", "Mã cư dân"), ("unit_code", "Mã căn hộ"), ("name", "Họ và tên"),
                  ("phone", "Điện thoại"), ("email", "Email"), ("kind", "Loại cư dân"), ("status", "Trạng thái")),
    "vehicles": (("plate", "Biển số"), ("resident_code", "Mã cư dân"), ("kind", "Loại xe"),
                 ("color", "Màu xe"), ("status", "Trạng thái")),
    "tasks": (("title", "Công việc"), ("description", "Mô tả"), ("assignee", "Phụ trách"),
              ("due_date", "Hạn hoàn thành"), ("priority", "Ưu tiên"), ("status", "Trạng thái")),
}
TERMS = {
    "units": {"status": {"occupied": "Đang sử dụng", "vacant": "Còn trống", "maintenance": "Bảo trì"}},
    "residents": {"kind": {"owner": "Chủ sở hữu", "tenant": "Người thuê", "member": "Thành viên"},
                  "status": {"active": "Đang cư trú", "inactive": "Đã rời đi"}},
    "vehicles": {"kind": {"car": "Ô tô", "motorbike": "Xe máy", "bicycle": "Xe đạp", "other": "Khác"},
                  "status": {"active": "Đang đăng ký", "inactive": "Đã ngừng"}},
    "tasks": {"priority": {"high": "Cao", "normal": "Bình thường", "low": "Thấp"},
              "status": {"open": "Chưa thực hiện", "doing": "Đang thực hiện", "done": "Hoàn thành", "cancelled": "Đã hủy"}},
}
VALID = {
    "units": "Diện tích là số dương. Tầng nằm trong số tầng/tầng hầm đã khai báo.",
    "residents": "Mã căn hộ phải tồn tại trong tòa đã chọn.",
    "vehicles": "Mã cư dân phải tồn tại trong tòa đã chọn.",
    "tasks": "Ngày Excel hoặc YYYY-MM-DD.",
}


def spec_for(entity):
    if entity not in SPECS:
        raise HTTPException(404, "Danh mục này chưa có biểu mẫu Excel.")
    return SPECS[entity]


def append(sheet, row):
    sheet.append(row)
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = "s"


def prepare(sheet, headers):
    append(sheet, headers)
    for cell in sheet[1]:
        cell.fill = PatternFill("solid", fgColor="115C4D")
        cell.font = Font(color="FFFFFF", bold=True)
    sheet.freeze_panes = "A2"
    for index, title in enumerate(headers, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = max(18, len(title) + 4)


def deliver(book, name):
    blob = BytesIO()
    book.save(blob)
    return Response(blob.getvalue(), media_type=MIME,
                    headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})


@router.get("/{entity}/template")
def template(entity: str, user: Read):
    spec = spec_for(entity)
    book = Workbook()
    book.active.title = "Dữ liệu"
    prepare(book.active, [title for _, title in spec])
    guide = book.create_sheet("Hướng dẫn")
    prepare(guide, ["Quy tắc nhập liệu"])
    append(guide, [VALID[entity]])
    titles = dict(spec)
    for field, values in TERMS[entity].items():
        append(guide, [f"{titles[field]} · {', '.join(values.values())}."])
    append(guide, ["Giữ nguyên hàng tiêu đề và tên sheet Dữ liệu. Mã và số điện thoại nên nhập dạng Text."])
    append(guide, ["Chọn tòa nhà trong phần mềm trước khi nhập. Hệ thống chỉ thêm bản ghi mới."])
    guide.column_dimensions["A"].width = 105
    return deliver(book, f"nonimake-{entity}-template")


def export_value(row, key, terms):
    if key == "unit_code":
        return row.unit.code
    if key == "resident_code":
        return row.resident.code
    value = getattr(row, key)
    return terms.get(key, {}).get(value, value)


@router.get("/{entity}/export")
def export(entity: str, db: DB, user: Write, scope: Scoped, building_id: int | None = Query(None, gt=0)):
    spec = spec_for(entity)
    if building_id:
        require_building(scope, building_id)
        scope = (building_id,)
    buildings = list(db.scalars(select(Building).where(sql_scope(Building, scope)).order_by(Building.code)))
    if not buildings:
        raise HTTPException(404, "Phạm vi hiện tại chưa có tòa nhà.")
    model = RESOURCES[entity].model
    rows = db.scalars(select(model).where(sql_scope(model, scope)).order_by(model.id).limit(MAX_EXPORT_ROWS + 1)).all()
    if len(rows) > MAX_EXPORT_ROWS:
        raise HTTPException(422, "Vượt quá 20.000 bản ghi. Hãy xuất theo từng tòa nhà.")
    if len(buildings) > 200:
        raise HTTPException(422, "Chọn tối đa 200 tòa cho mỗi tệp Excel.")
    book = Workbook()
    summary = book.active
    summary.title = "Tổng hợp" if len(buildings) > 1 else "Dữ liệu"
    sheets = {}
    counts = dict.fromkeys((building.id for building in buildings), 0)
    for building in buildings:
        sheet = book.create_sheet(f"Tòa {building.code}") if len(buildings) > 1 else summary
        prepare(sheet, [title for _, title in spec])
        sheets[building.id] = sheet
    for row in rows:
        append(sheets[row.building_id], [export_value(row, key, TERMS[entity]) for key, _ in spec])
        counts[row.building_id] += 1
    if len(buildings) > 1:
        prepare(summary, ["Mã tòa nhà", "Tên tòa nhà", "Số bản ghi"])
        for building in buildings:
            append(summary, [building.code, building.name, counts[building.id]])
    for sheet in sheets.values():
        sheet.auto_filter.ref = sheet.dimensions
    response = deliver(book, f"nonimake-{entity}")
    for building in buildings:
        audit(db, str(user.id), "export", entity, None, f"Excel · {counts[building.id]} bản ghi", building_id=building.id)
    db.commit()
    return response


def parse_workbook(raw):
    try:
        with ZipFile(BytesIO(raw)) as archive:
            members = archive.infolist()
            if len(members) > 120 or sum(member.file_size for member in members) > 30 * 1024 * 1024:
                raise ValueError("Archive size")
            if any(not member.filename.isascii() or member.flag_bits & 1 or len(member.filename) > 250
                   for member in members):
                raise ValueError("Archive member")
        return load_workbook(BytesIO(raw), data_only=False, read_only=True, keep_links=False)
    except Exception:
        raise HTTPException(422, "Tệp Excel không hợp lệ hoặc quá lớn. Hãy sử dụng mẫu .xlsx.") from None


def parse_row(cells, spec):
    if any(getattr(cell, "data_type", None) == "f" for cell in cells):
        raise ValueError("Công thức không được phép trong dữ liệu nhập.")
    data = {key: cell.value for (key, _), cell in zip(spec, cells) if cell.value not in (None, "")}
    for key in ("code", "phone", "plate", "unit_code", "resident_code"):
        if key in data and isinstance(data[key], int):
            data[key] = str(data[key])
    if isinstance(data.get("due_date"), datetime):
        data["due_date"] = data["due_date"].date()
    return data


def import_rows(db, entity, building_id, spec, raw, commit, actor):
    spec_resource = RESOURCES[entity]
    book = parse_workbook(raw)
    errors, examples, count = [], [], 0
    draft = db.begin_nested()
    try:
        if "Dữ liệu" not in book.sheetnames:
            raise HTTPException(422, "Thiếu sheet Dữ liệu trong tệp Excel.")
        sheet = book["Dữ liệu"]
        if sheet.max_row and sheet.max_row > MAX_IMPORT_ROWS + 1:
            raise HTTPException(422, "Mỗi lô nhập tối đa 2.000 dòng.")
        sheet.reset_dimensions()
        rows = sheet.iter_rows(min_row=1, max_col=len(spec) + 1)
        header = tuple(cell.value for cell in next(rows))
        if header[:-1] != tuple(title for _, title in spec) or header[-1]:
            raise HTTPException(422, "Tiêu đề Excel không khớp mẫu. Hãy tải lại mẫu cho danh mục này.")
        for number, cells in enumerate(rows, start=2):
            if number > MAX_IMPORT_ROWS + 1:
                raise HTTPException(422, "Mỗi lô nhập tối đa 2.000 dòng.")
            if not any(cell.value is not None for cell in cells):
                continue
            try:
                if cells[-1].value is not None:
                    raise ValueError("Cột dữ liệu ngoài mẫu.")
                data = parse_row(cells, spec)
                for field, values in TERMS[entity].items():
                    raw_value = str(data.get(field, ""))
                    if raw_value:
                        data[field] = next((key for key, label in values.items() if fold(raw_value) == fold(label)),
                                           raw_value.strip().lower())
                if entity in ("units", "tasks"):
                    data["building_id"] = building_id
                if entity in ("residents", "vehicles"):
                    model, key, id_key = ((Unit, "unit_code", "unit_id") if entity == "residents"
                                          else (Resident, "resident_code", "resident_id"))
                    code = str(data.pop(key, "")).strip().upper()
                    related = db.scalar(select(model.id).where(model.building_id == building_id, model.code == code))
                    if related is None:
                        raise ValueError("Mã căn hộ hoặc mã cư dân liên kết không tồn tại trong tòa.")
                    data[id_key] = related
                payload = spec_resource.schema.model_validate(data)
                if entity == "tasks":
                    candidates = db.execute(select(Task.title, Task.assignee).where(
                        Task.building_id == building_id, Task.due_date == payload.due_date))
                    if any(fold(title) == fold(payload.title) and fold(assignee or "") == fold(payload.assignee or "")
                           for title, assignee in candidates):
                        raise ValueError("Công việc trùng tiêu đề, hạn và người phụ trách trong tòa.")
                item = spec_resource.model(**validated_values(db, spec_resource, payload, None, (building_id,)))
                with db.begin_nested():
                    db.add(item)
                    db.flush()
                count += 1
                if len(examples) < 10:
                    examples.append({"line": number, "label": getattr(item, spec_resource.label)})
            except (ValueError, HTTPException, SQLAlchemyError) as error:
                if isinstance(error, ValidationError):
                    detail = "Kiểm tra giá trị cột " + ", ".join(str(item["loc"][0]) for item in error.errors()) + "."
                elif isinstance(error, IntegrityError):
                    detail = spec_resource.duplicate
                elif isinstance(error, HTTPException):
                    detail = error.detail
                elif isinstance(error, SQLAlchemyError):
                    detail = "Không thể ghi dòng dữ liệu."
                else:
                    detail = str(error)
                errors.append({"line": number, "message": detail})
        if not count and not errors:
            errors.append({"line": 2, "message": "Tệp chưa có dòng dữ liệu."})
        if commit and not errors:
            audit(db, actor, "import", entity, None, f"Excel · {count} bản ghi", building_id=building_id)
            draft.commit()
            db.commit()
        else:
            draft.rollback()
        return {"valid": count, "errors": errors, "examples": examples, "imported": count if commit and not errors else 0}
    except (BadZipFile, StopIteration, OSError, SyntaxError, ValueError):
        raise HTTPException(422, "Không đọc được dữ liệu trong tệp Excel.") from None
    finally:
        if draft.is_active:
            draft.rollback()
        book.close()


def run_import(app, entity, building_id, spec, raw, commit, actor):
    with app.state.session_factory() as db:
        if db.get(Building, building_id) is None:
            raise HTTPException(404, "Không tìm thấy tòa nhà.")
        # Start a real outer SQLite transaction before opening savepoints.
        if db.bind.dialect.name == "sqlite":
            db.connection().exec_driver_sql("BEGIN")
        return import_rows(db, entity, building_id, spec, raw, commit, actor)


@router.post("/{entity}/import")
async def receive(entity: str, request: Request, user: Write, scope: Scoped,
                  building_id: Annotated[int, Query(gt=0)], commit: bool = False):
    spec = spec_for(entity)
    require_building(scope, building_id)
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_FILE:
            raise HTTPException(413, "Tệp Excel vượt quá 5 MB.")
        data.extend(chunk)
    return await run_in_threadpool(run_import, request.app, entity, building_id, spec, bytes(data), commit, str(user.id))
