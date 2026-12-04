from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import seed_service


@pytest.fixture()
def app_ctx(tmp_path: Path):
    db_file = tmp_path / "test.db"
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "DATABASE_PATH": str(db_file),
            "DEMO_ADMIN_USERNAME": "demo_admin",
            "DEMO_ADMIN_PASSWORD": "AdminTestPassword123",
        }
    )
    conn = open_connection(str(db_file))
    init_db_schema(conn, app.config["SCHEMA_PATH"])
    seed_service.seed_demo_data(
        conn,
        admin_username="demo_admin",
        admin_password="AdminTestPassword123",
    )
    conn.close()
    return app


def test_init_and_seed_idempotent(tmp_path: Path):
    db_file = tmp_path / "idem.db"
    schema = str(Path(__file__).resolve().parent.parent / "database" / "schema.sql")
    conn = open_connection(str(db_file))
    assert init_db_schema(conn, schema) is True
    assert init_db_schema(conn, schema) is False

    s1 = seed_service.seed_demo_data(
        conn, admin_username="demo_admin", admin_password="AdminTestPassword123"
    )
    assert s1["admin_created"] == 1
    assert s1["sinh_vien_created"] == 20
    assert s1["giang_vien_created"] == 4

    s2 = seed_service.seed_demo_data(
        conn, admin_username="demo_admin", admin_password="AdminTestPassword123"
    )
    assert all(v == 0 for v in s2.values())
    conn.close()


def test_login_forced_password_change_and_lockout(app_ctx):
    client = app_ctx.test_client()

    # Redirect unauthenticated user to /login
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]

    # Student HVDEMO01 first login -> forced to change password
    resp = client.post(
        "/login",
        data={"username": "HVDEMO01", "password": "HVDEMO01"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/change-password" in resp.headers["Location"]

    # Trying to access / before changing password redirects to /change-password
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 302
    assert "/change-password" in resp.headers["Location"]

    # Changing password succeeds and unlocks /
    resp = client.post(
        "/change-password",
        data={
            "current_password": "HVDEMO01",
            "new_password": "NewStudentPass@2026",
            "confirm_password": "NewStudentPass@2026",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Học viên Demo 01" in resp.get_data(as_text=True)

    # Logout and test 5 failed attempts lockout
    client.post("/logout", follow_redirects=True)
    for _ in range(4):
        r = client.post("/login", data={"username": "HVDEMO01", "password": "wrong"})
        assert r.status_code == 401
    r5 = client.post("/login", data={"username": "HVDEMO01", "password": "wrong"})
    assert r5.status_code == 401
    assert "tạm khóa" in r5.get_data(as_text=True)

    # Even right password is rejected while locked
    r_locked = client.post(
        "/login", data={"username": "HVDEMO01", "password": "NewStudentPass@2026"}
    )
    assert r_locked.status_code == 401

    # D42: no login/logout events in nhat_ky_he_thong
    conn = open_connection(app_ctx.config["DATABASE_PATH"])
    rows = conn.execute(
        "SELECT action FROM nhat_ky_he_thong WHERE action LIKE '%LOGIN%' OR action LIKE '%LOGOUT%'"
    ).fetchall()
    assert len(rows) == 0
    conn.close()
