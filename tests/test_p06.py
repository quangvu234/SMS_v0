from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import seed_service


@pytest.fixture()
def app_p06(tmp_path: Path):
    db_file = tmp_path / "p06.db"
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


def _login_and_activate(client, username: str, password: str, new_pw: str | None = None):
    r = client.post("/login", data={"username": username, "password": password}, follow_redirects=False)
    if new_pw and "/change-password" in r.headers.get("Location", ""):
        client.post(
            "/change-password",
            data={"current_password": password, "new_password": new_pw, "confirm_password": new_pw},
        )


def test_all_ui_pages_render_and_no_external_cdn(app_p06):
    admin_c = app_p06.test_client()
    assert admin_c.get("/login").status_code == 200
    assert admin_c.get("/static/css/app.css").status_code == 200
    assert admin_c.get("/static/js/app.js").status_code == 200

    _login_and_activate(admin_c, "demo_admin", "AdminTestPassword123")
    admin_pages = [
        "/",
        "/profile",
        "/change-password",
        "/admin/khoa",
        "/admin/khoa/create",
        "/admin/chuyen-nganh",
        "/admin/chuyen-nganh/create",
        "/admin/khoa-tuyen-sinh",
        "/admin/khoa-tuyen-sinh/create",
        "/admin/lop-chuyen-nganh",
        "/admin/lop-chuyen-nganh/create",
        "/admin/mon-hoc",
        "/admin/mon-hoc/create",
        "/admin/hoc-ky",
        "/admin/hoc-ky/create",
        "/admin/sinh-vien",
        "/admin/sinh-vien/create",
        "/admin/giang-vien",
        "/admin/giang-vien/create",
        "/admin/accounts",
        "/admin/lop-hoc-phan",
        "/admin/lop-hoc-phan/create",
        "/admin/grade-requests",
        "/admin/grade-history",
        "/admin/audit-logs",
        "/reports/lhp",
        "/reports/lookup",
        "/reports/class-transcript",
        "/reports/students",
    ]
    for path in admin_pages:
        resp = admin_c.get(path)
        assert resp.status_code == 200, f"Failed GET {path}: {resp.status_code}"
        html = resp.get_data(as_text=True)
        assert "cdn." not in html.lower()
        assert "googleapis.com" not in html.lower()

    assert admin_c.get("/non-existent-route-404").status_code == 404

    gv_c = app_p06.test_client()
    _login_and_activate(gv_c, "GVDEMO01", "GVDEMO01", "Lecturer1Pass@2026")
    for path in [
        "/",
        "/profile",
        "/lecturer/courses",
        "/lecturer/grade-requests",
        "/reports/lhp",
        "/reports/lookup",
        "/reports/class-transcript",
        "/reports/students",
    ]:
        assert gv_c.get(path).status_code == 200

    sv_c = app_p06.test_client()
    _login_and_activate(sv_c, "HVDEMO01", "HVDEMO01", "Student1Pass@2026")
    for path in ["/", "/profile", "/student/courses", "/reports/student"]:
        assert sv_c.get(path).status_code == 200
