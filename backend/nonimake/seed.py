from datetime import datetime, time, timedelta, timezone

from .models import Building, Resident, Task, Unit, Vehicle
from .utils import VIETNAM_TIME, fold, plate_key, today


def insert(db, model, search, **values):
    row = model(**values, search_text=fold(search))
    db.add(row)
    return row


def load_demo(db):
    designs = [
        ("A", "Tháp A · Bình Minh", "Khu giả lập Nonimake, Lối A", 24, "active", 14),
        ("B", "Tháp B · An Nhiên", "Khu giả lập Nonimake, Lối B", 20, "active", 12),
        ("C", "Tháp C · Vườn Xanh", "Khu giả lập Nonimake, Lối C", 18, "active", 10),
        ("D", "Tháp D · Mây Trắng", "Khu giả lập Nonimake, Lối D", 16, "maintenance", 8),
        ("E", "Tháp E · Lam Sơn", "Khu giả lập Nonimake, Lối E", 21, "active", 13),
        ("F", "Tháp F · Thiên Thanh", "Khu giả lập Nonimake, Lối F", 20, "active", 11),
        ("G", "Tháp G · Hải Vân", "Khu giả lập Nonimake, Lối G", 25, "active", 15),
        ("H", "Tháp H · Thảo Nguyên", "Khu giả lập Nonimake, Lối H", 22, "active", 12),
    ]
    buildings = []
    serial = 0
    for index, (code, name, address, floors, state, capacity) in enumerate(designs):
        project = ("Bình Minh", "An Phú", "Thiên Thanh")[index // 3]
        zone = "Khu Đông" if index % 3 else "Khu Tây"
        group = "Danh mục A" if index % 2 == 0 else "Danh mục B"
        building = insert(db, Building, f"{code} {name} {address} {project} {zone} {group}", code=code,
                          name=f"{name} (DEMO)", address=address, floors=floors, status=state, basements=2,
                          project=project, zone=zone, group_name=group, management="Ban quản lý DEMO")
        db.flush()
        buildings.append(building)
        for offset in range(capacity):
            floor = 1 + offset // 4
            unit_code = f"{code}-{floor:02d}{offset % 4 + 1:02d}"
            state = "maintenance" if offset == capacity - 1 else "vacant" if offset > capacity - 4 else "occupied"
            unit = insert(db, Unit, unit_code, building_id=building.id, code=unit_code,
                          floor=floor, area=54 + (offset % 7) * 5.5, status=state)
            db.flush()
            if state != "occupied":
                continue
            for member in range(1 + (offset % 3 != 0)):
                serial += 1
                name = f"Cư dân mẫu {serial:02d}"
                email = f"cu-dan-{serial:02d}@example.invalid"
                resident = insert(db, Resident, f"CD-{serial:04d} {name} {email}", unit_id=unit.id, building_id=building.id,
                                  code=f"CD-{serial:04d}", name=name,
                                  email=email, kind="member" if member else ("owner" if serial % 2 else "tenant"),
                                  status="active")
                db.flush()
                if not member:
                    plate = f"MAU-{serial:04d}"
                    insert(db, Vehicle, f"{plate} {plate_key(plate)}", resident_id=resident.id,
                           plate=plate, plate_key=plate_key(plate), building_id=building.id,
                           kind="car" if serial % 4 == 0 else "motorbike", status="active")

    entries = [
        ("Kiểm tra hệ thống bơm nước", "Tổ kỹ thuật", "high", "doing", -2, 5, 0, 0),
        ("Rà soát đèn hành lang tầng 5", "Tổ kỹ thuật", "normal", "open", -1, 4, 1, 0),
        ("Kiểm tra cửa thoát hiểm", "Tổ an ninh", "high", "open", 0, 1, 2, 0),
        ("Bảo dưỡng thang máy định kỳ", "Tổ kỹ thuật", "high", "doing", 1, 3, 0, 0),
        ("Đối chiếu danh sách xe đăng ký", "Tổ lễ tân", "normal", "open", 3, 0, 1, 0),
        ("Làm sạch sảnh tầng trệt", "Tổ vệ sinh", "low", "done", 0, 0, 1, 0),
        ("Kiểm tra biển chỉ dẫn tầng hầm", "Tổ an ninh", "normal", "done", -1, 3, 0, 1),
        ("Cập nhật sơ đồ liên hệ nội bộ", "Ban quản lý", "low", "done", -1, 1, 2, 1),
        ("Kiểm tra van cấp nước tầng trệt", "Tổ kỹ thuật", "normal", "done", -3, 5, 0, 3),
        ("Rà soát thẻ ra vào", "Tổ an ninh", "normal", "done", -4, 4, 3, 4),
        ("Vệ sinh khu vực nhận hàng", "Tổ vệ sinh", "low", "done", -5, 6, 2, 5),
        ("Kiểm kê dụng cụ trực ca", "Ban quản lý", "normal", "open", 4, 6, 3, 0),
        ("Thay biển phòng kỹ thuật", "Tổ kỹ thuật", "low", "done", 0, 2, 0, 0),
        ("Kiểm tra khóa cổng phụ", "Tổ an ninh", "normal", "open", 5, 0, 2, 0),
    ]
    entries += [(f"Kiểm tra sảnh tháp {designs[index][0]}", "Tổ vận hành", "normal", "open",
                 index - 5, index - 3, index, 0) for index in range(4, 8)]
    day = today()
    for title, assignee, priority, status, due, age, building, completion_age in entries:
        created = datetime.combine(day - timedelta(days=age), time(8), VIETNAM_TIME)
        insert(db, Task, f"{title} {assignee}", building_id=buildings[building].id,
               title=title, assignee=assignee, priority=priority, status=status,
               due_date=day + timedelta(days=due),
               created_at=created.astimezone(timezone.utc).replace(tzinfo=None),
               completed_on=day - timedelta(days=completion_age) if status == "done" else None)
