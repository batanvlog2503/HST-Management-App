import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from nonimake.app import create_app
from test_operations import HEADER, PASSWORD, SETUP, building, register, sign_in, unit


def test_sqlite_snapshot_restores_into_postgresql(tmp_path):
    test_url = os.getenv("NONIMAKE_POSTGRES_TEST_URL")
    if not test_url:
        pytest.skip("Set NONIMAKE_POSTGRES_TEST_URL to an isolated PostgreSQL test database.")
    with TestClient(create_app(tmp_path / "sqlite", test_mode=True, demo_mode=False), headers=HEADER) as source:
        assert source.post("/api/setup", json=SETUP).status_code == 201
        building(source, "M1")
        building(source, "M2")
        assert unit(source, 2, "PORTABLE").status_code == 201
        register(source, "operator", [2])
        file = source.post("/api/backups").json()["filename"]
        data = source.get(f"/api/backups/{file}/download").content

    schema = "nonimake_test_" + uuid4().hex
    server = create_engine(test_url)
    destination = tmp_path / "postgres"
    destination.mkdir()
    (destination / "backup.key").write_bytes((tmp_path / "sqlite" / "backup.key").read_bytes())
    with server.begin() as connection:
        connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
    url = make_url(test_url).update_query_dict({"options": f"-csearch_path={schema}"})
    try:
        with TestClient(create_app(destination, url, test_mode=True, demo_mode=False), headers=HEADER) as target:
            assert target.get("/api/health").json()["database"] == "postgresql"
            assert target.post("/api/setup", json=SETUP).status_code == 201
            imported = target.post("/api/backups/import", content=data)
            assert imported.status_code == 201, imported.text
            result = target.post("/api/backups/restore", json={
                "filename": imported.json()["filename"], "password": PASSWORD, "confirmation": "PHỤC HỒI",
            })
            assert result.status_code == 200, result.text
            sign_in(target, "tester")
            assert [item["id"] for item in target.get("/api/portfolio").json()] == [2]
            assert target.get("/api/units?q=PORTABLE").json()["total"] == 1
            assert target.get("/api/buildings/1").status_code == 404
            assert unit(target, 2, "PG-NEXT").status_code == 201
            sign_in(target)
            assert building(target, "M3")["id"] == 3
            backup = target.post("/api/backups?building_id=2").json()
            assert target.get(f"/api/backups/{backup['filename']}/inspect").json()["building"]["matches"]
    finally:
        with server.begin() as connection:
            connection.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
        server.dispose()
