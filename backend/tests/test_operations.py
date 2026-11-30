from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
import pytest
from sqlalchemy import create_engine, select

from nonimake.app import create_app
from nonimake.models import AuditLog
from nonimake.utils import today

PASSWORD = " SyntheticPass-2026 "
HEADER = {"X-Nonimake-Request": "1"}
SETUP = {"display_name": "Quản trị DEMO", "username": "admin", "company_name": "Đơn vị giả lập", "password": PASSWORD}


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path, test_mode=True, demo_mode=True)
    with TestClient(app, headers=HEADER) as client:
        assert client.post("/api/setup", json=SETUP).status_code == 201
        yield client


def building(client, code="M1"):
    response = client.post("/api/buildings", json={"code": code, "name": "Tòa nhà thử nghiệm", "address": "Địa chỉ DEMO",
                                                  "status": "active", "floors": 4, "basements": 1})
    assert response.status_code == 201, response.text
    return response.json()


def unit(client, building_id=1, code="1203", **changes):
    payload = {"code": code, "building_id": building_id, "floor": 2, "area": 70, "status": "occupied", **changes}
    response = client.post("/api/units", json=payload)
    return response


def register(client, role, grants, username="tester"):
    response = client.post("/api/users", json={
        "username": username, "display_name": "Mẫu điều hành", "password": PASSWORD, "active": True,
        "role": role, "building_ids": grants,
    })
    assert response.status_code == 201, response.text
    return response.json()


def sign_in(client, username="admin"):
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response


def test_demo_dashboard_and_persistence(tmp_path):
    with TestClient(create_app(tmp_path, test_mode=True, demo_mode=True), headers=HEADER) as c:
        assert c.get("/api/setup").json()["demo"]
        assert c.get("/api/dashboard").status_code == 401
        response = c.post("/api/setup", json=SETUP)
        assert response.status_code == 201
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=strict" in response.headers["set-cookie"]
        assert c.post("/api/setup", json=SETUP).status_code == 409
        dashboard = c.get("/api/dashboard").json()
        assert dashboard["buildings"] == len(dashboard["portfolio"]) == 8
        assert len({item["project"] for item in dashboard["portfolio"]}) >= 2
        assert sum(dashboard["unit_counts"].values()) == sum(tower["units"] for tower in dashboard["portfolio"])
        selection = c.get("/api/dashboard", headers={"X-Building-Scope": "2,4"}).json()
        assert [item["id"] for item in selection["portfolio"]] == [2, 4]
        ninth = building(c)
        assert c.get("/api/dashboard").json()["buildings"] == 9
    with TestClient(create_app(tmp_path, test_mode=True, demo_mode=True), headers=HEADER) as c:
        sign_in(c)
        assert c.get(f"/api/buildings/{ninth['id']}").json()["code"] == "M1"


def test_setup_without_demo_creates_empty_database(tmp_path):
    with TestClient(create_app(tmp_path, test_mode=True, demo_mode=False), headers=HEADER) as c:
        assert not c.get("/api/setup").json()["demo"]
        assert c.post("/api/setup", json=SETUP).status_code == 201
        assert c.get("/api/dashboard").json()["buildings"] == 0


def test_scope_covers_detail_mutation_search_map_excel_and_audit(client):
    one = unit(client, 1, "TENANT-A").json()
    two = unit(client, 2, "TENANT-B").json()
    row = register(client, "operator", [1])
    sign_in(client, "tester")
    assert [item["id"] for item in client.get("/api/portfolio").json()] == [1]
    assert client.get("/api/buildings/2").status_code == 404
    assert client.get(f"/api/units/{two['id']}").status_code == 404
    assert client.get(f"/api/units/{one['id']}").status_code == 200
    assert client.delete(f"/api/units/{two['id']}").status_code == 404
    assert client.put(f"/api/units/{two['id']}", json={"building_id": 1, "code": "P", "floor": 2, "area": 40,
                                                      "status": "vacant"}).status_code == 404
    assert unit(client, 2, "INJECTED").status_code == 404
    assert not client.get("/api/search?q=TENANT-B").json()
    assert client.get("/api/dashboard").json()["buildings"] == 1
    assert not client.get("/api/units?building_id=2").json()["items"]
    assert client.get("/api/dashboard", headers={"X-Building-Scope": "2"}).status_code == 403
    assert client.get("/api/units-map?building_id=2").status_code == 404
    assert client.get("/api/lookups/units", params={"selected": two["id"]}).status_code == 200
    assert all(item["id"] != two["id"] for item in client.get("/api/lookups/units", params={"selected": two["id"]}).json())
    assert client.get("/api/building-image/2").status_code == 404
    assert client.get("/api/excel/units/export?building_id=2").status_code == 404
    export = load_workbook(BytesIO(client.get("/api/excel/units/export").content))
    assert export.sheetnames == ["Dữ liệu"]
    assert "TENANT-A" in {value[0] for value in export.active.values}
    assert "TENANT-B" not in {value[0] for value in export.active.values}
    assert {entry["building_id"] for entry in client.get("/api/audit").json()["items"]} == {1}
    assert client.post("/api/backups").status_code == 403
    assert row["building_ids"] == [1]


def test_viewer_and_grant_revocation(client):
    viewer = register(client, "viewer", [1, 3], "auditviewer")
    cookie = sign_in(client, "auditviewer").cookies.get("nonimake_session_demo")
    assert client.get("/api/dashboard").json()["buildings"] == 2
    assert unit(client, 1, "VIEWER").status_code == 403
    assert client.get("/api/excel/units/export").status_code == 403
    assert client.get("/api/users").status_code == 403
    sign_in(client)
    response = client.put(f"/api/users/{viewer['id']}", json={
        "username": viewer["username"], "display_name": viewer["display_name"], "role": "viewer",
        "active": True, "building_ids": [3],
    })
    assert response.status_code == 200, response.text
    assert client.get("/api/auth/me", headers={"cookie": f"nonimake_session_demo={cookie}"}).status_code == 401
    sign_in(client, "auditviewer")
    assert [item["id"] for item in client.get("/api/portfolio").json()] == [3]


def test_crud_constraints_and_audit(client):
    a_id = unit(client, 1, "DUP-X").json()["id"]
    b_id = unit(client, 2, "DUP-X").json()["id"]
    assert a_id != b_id
    assert unit(client, 1, "dup-x").status_code == 409
    assert unit(client, 1, "INVALID", floor=200).status_code == 422
    row = client.get(f"/api/units/{a_id}").json()
    sample = {"unit_id": a_id, "code": "RV-M1", "name": "Cư dân kiểm thử Đỗ", "kind": "owner", "status": "active"}
    person = client.post("/api/residents", json=sample)
    assert person.status_code == 201, person.text
    invalid = client.put(f"/api/units/{a_id}", json={"building_id": 1, "code": "DUP-X", "floor": 2, "area": 70, "status": "vacant"})
    assert invalid.status_code == 409
    assert client.get("/api/search?q=cu dan kiem thu do").json()[0]["entity"] in ("residents", "vehicles")
    assert client.get("/api/search?q=%25_").json() == []
    vehicle = {"resident_id": person.json()["id"], "plate": "AB-123", "kind": "car", "status": "active"}
    v = client.post("/api/vehicles", json=vehicle)
    assert v.status_code == 201
    assert client.post("/api/vehicles", json={**vehicle, "plate": "AB.123"}).status_code == 409
    assert client.delete(f"/api/units/{a_id}").status_code == 409
    assert client.put(f"/api/units/{a_id}", json={"building_id": 2, "code": "OTHER", "floor": 2, "area": 70, "status": "occupied"}).status_code == 409
    assert client.delete(f"/api/vehicles/{v.json()['id']}").status_code == 204
    assert client.delete(f"/api/residents/{person.json()['id']}").status_code == 204
    assert client.delete(f"/api/units/{a_id}", headers={"If-Unmodified-Since": "stale"}).status_code == 409
    assert client.delete(f"/api/units/{a_id}", headers={"If-Unmodified-Since": row["updated_at"]}).status_code == 204
    audit = client.app.state.session_factory()
    try:
        labels = audit.scalars(select(AuditLog.label)).all()
        assert not any("Cư dân kiểm thử" in label or "AB-123" in label for label in labels)
    finally:
        audit.close()


def make_excel(headers, rows):
    book = Workbook()
    book.active.title = "Dữ liệu"
    book.active.append(headers)
    for row in rows:
        book.active.append(row)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_excel_preview_duplicate_formula_and_atomic_import(client):
    template = client.get("/api/excel/units/template")
    headers = list(next(load_workbook(BytesIO(template.content)).active.values))
    sample = ("XLS-03", 3, "", 67.2, "vacant")
    import_path = "/api/excel/units/import?building_id=1"
    mixed = make_excel(headers, [sample, sample, ("=1+1", 3, "", 22, "vacant")])
    preview = client.post(import_path, content=mixed)
    assert preview.status_code == 200, preview.text
    assert preview.json()["valid"] == 1 and len(preview.json()["errors"]) == 2
    rejected = client.post(import_path + "&commit=true", content=mixed).json()
    assert rejected["imported"] == 0
    assert client.get("/api/units?q=XLS-03").json()["total"] == 0
    workbook = make_excel(headers, [sample])
    assert client.post(import_path, content=workbook).json()["valid"] == 1
    assert client.get("/api/units?q=XLS-03").json()["total"] == 0
    assert client.post(import_path + "&commit=true", content=workbook).json()["imported"] == 1
    assert client.get("/api/units?q=XLS-03").json()["total"] == 1
    exported = load_workbook(BytesIO(client.get("/api/excel/units/export").content))
    assert len(exported.sheetnames) == 9
    assert exported.sheetnames[0] == "Tổng hợp"


def test_full_and_partial_backup(client):
    partial = client.post("/api/backups?building_id=1").json()["filename"]
    full = client.post("/api/backups").json()["filename"]
    blob = client.get(f"/api/backups/{full}/download").content
    assert b"C\xc6\xb0 d\xc3\xa2n m\xe1\xba\xabu" not in blob
    damaged = blob[:30] + b"damaged"
    assert client.post("/api/backups/import", content=damaged).status_code == 422
    assert client.post("/api/backups/import", content=blob).status_code == 201
    a = unit(client, 1, "RESTORE-A").json()["id"]
    b = unit(client, 2, "RESTORE-B").json()["id"]

    def restore(file, password=PASSWORD):
        return client.post("/api/backups/restore", json={"filename": file, "password": password, "confirmation": "PHỤC HỒI"})

    assert restore(partial, "Wrong synthetic value").status_code == 403
    result = restore(partial)
    assert result.status_code == 200 and not result.json()["signed_out"]
    assert client.get(f"/api/units/{a}").status_code == 404
    assert client.get(f"/api/units/{b}").status_code == 200
    assert any(file["kind"] == "pre-restore" for file in client.get("/api/backups").json())
    assert restore(full).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    sign_in(client)
    assert client.get(f"/api/units/{b}").status_code == 404
    assert client.get("/api/dashboard").json()["buildings"] == 8


def test_origin_rate_limit_and_body_constraints(tmp_path):
    with TestClient(create_app(tmp_path, test_mode=True), headers=HEADER) as c:
        assert c.post("/api/setup", json=SETUP, headers={"Origin": "http://untrusted.invalid"}).status_code == 403
        assert c.post("/api/setup", json=SETUP, headers={"X-Nonimake-Request": "0"}).status_code == 403
        assert c.get("/api/health", headers={"Host": "untrusted.invalid"}).status_code == 400
        assert c.post("/api/setup", json=SETUP).status_code == 201
        assert c.post("/api/auth/logout").status_code == 204
        for _ in range(10):
            assert c.post("/api/auth/login", json={"username": "admin", "password": "bad"}).status_code == 401
        response = c.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
        assert response.status_code == 429 and response.headers["Retry-After"] == "900"
        assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_task_completion_is_reflected_in_dashboard(client):
    payload = {"building_id": 1, "title": "Kiểm tra dữ liệu", "due_date": today().isoformat(), "priority": "normal", "status": "open"}
    t = client.post("/api/tasks", json=payload).json()
    assert t["completed_on"] is None
    endpoint = f"/api/tasks/{t['id']}"
    start = client.get("/api/dashboard", headers={"X-Building-Scope": "1"}).json()["series"][-1]["completed"]
    result = client.put(endpoint, json={**payload, "status": "done"}).json()
    assert result["completed_on"] == today().isoformat()
    assert client.get("/api/dashboard", headers={"X-Building-Scope": "1"}).json()["series"][-1]["completed"] == start + 1
    assert client.put(endpoint, json=payload).json()["completed_on"] is None


def test_demo_backup_and_database_cannot_cross_into_operating_mode(tmp_path):
    demo = tmp_path / "demo"
    with TestClient(create_app(demo, test_mode=True, demo_mode=True), headers=HEADER) as c:
        assert c.post("/api/setup", json=SETUP).status_code == 201
        snapshot = c.post("/api/backups").json()["filename"]
        blob = c.get(f"/api/backups/{snapshot}/download").content
    with pytest.raises(RuntimeError, match="chế độ|Chế độ"):
        with TestClient(create_app(demo, test_mode=True, demo_mode=False), headers=HEADER):
            pass
    operating = tmp_path / "operating"
    operating.mkdir()
    (operating / "backup.key").write_bytes((demo / "backup.key").read_bytes())
    with TestClient(create_app(operating, test_mode=True, demo_mode=False), headers=HEADER) as c:
        assert c.post("/api/setup", json=SETUP).status_code == 201
        response = c.post("/api/backups/import", content=blob)
        assert response.status_code == 422 and "DEMO" in response.json()["detail"]
        assert c.get("/api/dashboard").json()["buildings"] == 0


def test_automatic_backup_config_and_interval(tmp_path):
    directory = tmp_path / "external-archive"
    with TestClient(create_app(tmp_path / "data", test_mode=True, backup_dir=directory, automatic_hours=24),
                    headers=HEADER) as c:
        from nonimake.backup import automatic_backup
        automatic_backup(c.app)
        assert not list(directory.glob("*.nmb"))
        assert c.post("/api/setup", json=SETUP).status_code == 201
        assert c.get("/api/backups/status").json() == {"hours": 24, "error": ""}
        automatic_backup(c.app)
        automatic_backup(c.app)
        files = list(directory.glob("*.nmb"))
        assert len(files) == 1 and files[0].name.startswith("backup-")
        assert c.get(f"/api/backups/{files[0].name}/inspect").json()["building"] is None
