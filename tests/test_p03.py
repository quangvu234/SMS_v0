from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import seed_service


@pytest.fixture()
def app_p03(tmp_path: Path):
    db_file = tmp_path / "p03.db"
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


def _login_and_change_if_needed(client, username: str, password: str, new_pw: str | None = None):
    r = client.post("/login", data={"username": username, "password": password}, follow_redirects=False)
    if new_pw and "/change-password" in r.headers.get("Location", ""):
        client.post(
            "/change-password",
            data={"current_password": password, "new_password": new_pw, "confirm_password": new_pw},
        )


def test_create_delete_course_and_auto_enrollment(app_p03):
    client = app_p03.test_client()
    _login_and_change_if_needed(client, "demo_admin", "AdminTestPassword123")

    conn = open_connection(app_p03.config["DATABASE_PATH"])
    mon_it102 = conn.execute("SELECT id FROM mon_hoc WHERE ma_mon = 'IT102'").fetchone()["id"]
    mon_en101 = conn.execute("SELECT id FROM mon_hoc WHERE ma_mon = 'EN101'").fetchone()["id"]
    hk_26_1 = conn.execute("SELECT id FROM hoc_ky WHERE nam_bat_dau = 2026 AND so_hoc_ky = 1").fetchone()["id"]
    hk_25_1 = conn.execute("SELECT id FROM hoc_ky WHERE nam_bat_dau = 2025 AND so_hoc_ky = 1").fetchone()["id"]
    gv1 = conn.execute("SELECT id FROM giang_vien WHERE ma_gv = 'GVDEMO01'").fetchone()["id"]
    k25_ktpm = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K25-KTPM'").fetchone()["id"]
    k25_qtkd = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K25-QTKD'").fetchone()["id"]
    k26_ktpm = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K26-KTPM'").fetchone()["id"]
    conn.close()

    # Reject mixed cohorts (BRL-07)
    r_mix = client.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-MIX-FAIL",
            "mon_hoc_id": str(mon_en101),
            "hoc_ky_id": str(hk_26_1),
            "giang_vien_id": str(gv1),
            "lop_cn_ids": [str(k25_ktpm), str(k26_ktpm)],
        },
    )
    assert r_mix.status_code == 400

    # Reject past semester (A-06)
    r_past = client.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-PAST-FAIL",
            "mon_hoc_id": str(mon_en101),
            "hoc_ky_id": str(hk_25_1),
            "giang_vien_id": str(gv1),
            "lop_cn_ids": [str(k25_ktpm)],
        },
    )
    assert r_past.status_code == 409

    # Reject duplicate subject in same semester (BRL-12) -> LHP-26HK1-IT101-K26 already has K26-KTPM in IT101 HK1 2026
    r_dup = client.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-DUP-FAIL",
            "mon_hoc_id": str(conn.execute("SELECT id FROM mon_hoc WHERE ma_mon='IT101'").fetchone()["id"] if False else "1"),
            "hoc_ky_id": str(hk_26_1),
            "giang_vien_id": str(gv1),
            "lop_cn_ids": [str(k26_ktpm)],
        },
    )
    assert r_dup.status_code == 409

    # Create valid LHP for K25-QTKD on EN101 in 2026-2027 HK1 (skips HVDEMO10 who is THOI_HOC!)
    r_ok = client.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-26HK1-EN101-K25",
            "mon_hoc_id": str(mon_en101),
            "hoc_ky_id": str(hk_26_1),
            "giang_vien_id": str(gv1),
            "lop_cn_ids": [str(k25_qtkd)],
        },
        follow_redirects=False,
    )
    assert r_ok.status_code == 302

    conn = open_connection(app_p03.config["DATABASE_PATH"])
    lhp = conn.execute(
        "SELECT * FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK1-EN101-K25'"
    ).fetchone()
    assert lhp is not None
    enrolled_sv = [
        r["ma_sv"]
        for r in conn.execute(
            """
            SELECT sv.ma_sv FROM ket_qua_hoc_tap kq
            JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
            WHERE kq.lop_hoc_phan_id = ?
            ORDER BY sv.ma_sv
            """,
            (lhp["id"],),
        ).fetchall()
    ]
    assert enrolled_sv == ["HVDEMO08", "HVDEMO09"]  # HVDEMO10 is THOI_HOC so excluded
    conn.close()

    # Delete one enrollment without grades -> succeeds
    conn = open_connection(app_p03.config["DATABASE_PATH"])
    kq_08 = conn.execute(
        """
        SELECT kq.id FROM ket_qua_hoc_tap kq
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        WHERE kq.lop_hoc_phan_id = ? AND sv.ma_sv = 'HVDEMO08'
        """,
        (lhp["id"],),
    ).fetchone()["id"]
    conn.close()

    r_del_enr = client.post(
        f"/admin/lop-hoc-phan/{lhp['id']}/enrollments/{kq_08}/delete",
        follow_redirects=True,
    )
    assert r_del_enr.status_code == 200
    assert "Đã xóa bản ghi ghi danh" in r_del_enr.get_data(as_text=True)

    # Delete LHP without grades -> succeeds
    r_del_lhp = client.post(
        f"/admin/lop-hoc-phan/{lhp['id']}/delete", follow_redirects=True
    )
    assert r_del_lhp.status_code == 200
    assert "Đã xóa lớp học phần" in r_del_lhp.get_data(as_text=True)

    # Cannot delete LHP that has grades (LHP-26HK1-BA101)
    conn = open_connection(app_p03.config["DATABASE_PATH"])
    ba101_id = conn.execute("SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK1-BA101'").fetchone()["id"]
    conn.close()
    r_del_graded = client.post(f"/admin/lop-hoc-phan/{ba101_id}/delete", follow_redirects=True)
    assert "đã có điểm" in r_del_graded.get_data(as_text=True)


def test_retake_enrollment_and_role_scoping(app_p03):
    admin_client = app_p03.test_client()
    _login_and_change_if_needed(admin_client, "demo_admin", "AdminTestPassword123")

    conn = open_connection(app_p03.config["DATABASE_PATH"])
    mon_it102 = conn.execute("SELECT id FROM mon_hoc WHERE ma_mon = 'IT102'").fetchone()["id"]
    hk_26_2 = conn.execute("SELECT id FROM hoc_ky WHERE nam_bat_dau = 2026 AND so_hoc_ky = 2").fetchone()["id"]
    gv2 = conn.execute("SELECT id FROM giang_vien WHERE ma_gv = 'GVDEMO02'").fetchone()["id"]
    k26_ktpm = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K26-KTPM'").fetchone()["id"]
    conn.close()

    # Open K2026 IT102 LHP in 2026-2027 HK2
    r = admin_client.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-26HK2-IT102-K26",
            "mon_hoc_id": str(mon_it102),
            "hoc_ky_id": str(hk_26_2),
            "giang_vien_id": str(gv2),
            "lop_cn_ids": [str(k26_ktpm)],
        },
    )
    assert r.status_code == 302

    conn = open_connection(app_p03.config["DATABASE_PATH"])
    lhp_retake_id = conn.execute(
        "SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK2-IT102-K26'"
    ).fetchone()["id"]
    lhp_gv1_id = conn.execute(
        "SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK1-BA101'"
    ).fetchone()["id"]
    conn.close()

    # HVDEMO02 passed IT102 -> rejected for retake
    r_pass = admin_client.post(
        f"/admin/lop-hoc-phan/{lhp_retake_id}/retake",
        data={"ma_sv": "HVDEMO02"},
    )
    assert r_pass.status_code == 409

    # HVDEMO01 (K2025) failed locked IT102 -> accepted for retake in K2026 LHP!
    r_retake = admin_client.post(
        f"/admin/lop-hoc-phan/{lhp_retake_id}/retake",
        data={"ma_sv": "HVDEMO01"},
        follow_redirects=True,
    )
    assert r_retake.status_code == 200
    assert "Học lại" in r_retake.get_data(as_text=True)

    # Lecturer IDOR check: GVDEMO02 cannot view GVDEMO01's LHP
    gv2_client = app_p03.test_client()
    _login_and_change_if_needed(gv2_client, "GVDEMO02", "GVDEMO02", "Lecturer2Pass@2026")
    assert gv2_client.get(f"/lecturer/courses/{lhp_retake_id}").status_code == 200
    assert gv2_client.get(f"/lecturer/courses/{lhp_gv1_id}").status_code == 403

    # Student HVDEMO01 sees own retake course in /student/courses
    sv_client = app_p03.test_client()
    _login_and_change_if_needed(sv_client, "HVDEMO01", "HVDEMO01", "Student1Pass@2026")
    r_sv = sv_client.get("/student/courses")
    assert r_sv.status_code == 200
    html = r_sv.get_data(as_text=True)
    assert "LHP-26HK2-IT102-K26" in html
    assert "Học lại" in html
