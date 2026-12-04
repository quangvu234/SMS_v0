from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import report_service, seed_service


@pytest.fixture()
def app_p05(tmp_path: Path):
    db_file = tmp_path / "p05.db"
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


def test_weighted_gpa_and_retake_official_rule():
    # Example from P05: 3 TC @ 8.00 + 2 TC @ 4.00 => 6.40, passed=3, graded=5
    res = report_service.compute_weighted_gpa(
        [
            {"diem_tk_100": 800, "so_tin_chi_snapshot": 3, "dat": 1},
            {"diem_tk_100": 400, "so_tin_chi_snapshot": 2, "dat": 0},
        ]
    )
    assert res["gpa"] == Decimal("6.40")
    assert res["gpa_str"] == "6.40"
    assert res["passed_credits"] == 3
    assert res["graded_credits"] == 5
    assert res["xep_loai"] == "Trung bình"

    # Empty denominator -> Chưa có điểm
    empty = report_service.compute_weighted_gpa(
        [{"diem_tk_100": None, "so_tin_chi_snapshot": 3, "dat": None}]
    )
    assert empty["gpa"] is None
    assert empty["gpa_str"] == "Chưa có điểm"


def test_transcripts_permissions_privacy_and_official_progression(app_p05):
    admin_c = app_p05.test_client()
    _login_and_activate(admin_c, "demo_admin", "AdminTestPassword123")

    gv4_c = app_p05.test_client()
    _login_and_activate(gv4_c, "GVDEMO04", "GVDEMO04", "Lecturer4Pass@2026")

    sv1_c = app_p05.test_client()
    _login_and_activate(sv1_c, "HVDEMO01", "HVDEMO01", "Student1Pass@2026")

    conn = open_connection(app_p05.config["DATABASE_PATH"])
    lhp_it101_id = conn.execute(
        "SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-25HK1-IT101'"
    ).fetchone()["id"]
    k25_qtkd_id = conn.execute(
        "SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K25-QTKD'"
    ).fetchone()["id"]
    sv1_id = conn.execute("SELECT id FROM sinh_vien WHERE ma_sv = 'HVDEMO01'").fetchone()["id"]
    sv2_id = conn.execute("SELECT id FROM sinh_vien WHERE ma_sv = 'HVDEMO02'").fetchone()["id"]
    mon_it102_id = conn.execute("SELECT id FROM mon_hoc WHERE ma_mon = 'IT102'").fetchone()["id"]
    hk_26_2_id = conn.execute("SELECT id FROM hoc_ky WHERE nam_bat_dau = 2026 AND so_hoc_ky = 2").fetchone()["id"]
    gv2_id = conn.execute("SELECT id FROM giang_vien WHERE ma_gv = 'GVDEMO02'").fetchone()["id"]
    k26_ktpm_id = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K26-KTPM'").fetchone()["id"]
    conn.close()

    # D15: Any lecturer (GVDEMO04) can read LHP transcript of LHP-25HK1-IT101
    r_gv_lhp = gv4_c.get(f"/reports/lhp/{lhp_it101_id}")
    assert r_gv_lhp.status_code == 200
    assert "HVDEMO01" in r_gv_lhp.get_data(as_text=True)

    # Student cannot access LHP transcript, Class transcript, or another student's transcript
    assert sv1_c.get(f"/reports/lhp/{lhp_it101_id}").status_code == 403
    assert sv1_c.get("/reports/class-transcript").status_code == 403
    assert sv1_c.get("/reports/students").status_code == 403
    assert sv1_c.get(f"/reports/student/{sv2_id}").status_code == 403

    # Class transcript includes HVDEMO10 (THOI_HOC, never enrolled) with "Chưa có điểm"
    r_cls = gv4_c.get(f"/reports/class-transcript?lop_cn_id={k25_qtkd_id}")
    assert r_cls.status_code == 200
    cls_html = r_cls.get_data(as_text=True)
    assert "HVDEMO10" in cls_html
    assert "Chưa có điểm" in cls_html

    # Privacy NFR-05: personal transcript does NOT expose email, phone, DOB, hometown
    r_my = sv1_c.get("/reports/student")
    assert r_my.status_code == 200
    my_html = r_my.get_data(as_text=True)
    assert "HVDEMO01" in my_html
    assert "example.invalid" not in my_html
    assert "0910000001" not in my_html
    assert "2007-03-15" not in my_html
    assert "Hà Nội" not in my_html

    # Retake progression: HVDEMO01 (passed IT101 8.35, failed IT102 3.85 => GPA 6.10, passed 3, graded 6)
    # Enroll retake in IT102 (incomplete grades) -> cumulative GPA stays 6.10!
    admin_c.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-26HK2-IT102-K26",
            "mon_hoc_id": str(mon_it102_id),
            "hoc_ky_id": str(hk_26_2_id),
            "giang_vien_id": str(gv2_id),
            "lop_cn_ids": [str(k26_ktpm_id)],
        },
    )
    conn = open_connection(app_p05.config["DATABASE_PATH"])
    lhp_retake_id = conn.execute(
        "SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK2-IT102-K26'"
    ).fetchone()["id"]
    conn.close()
    admin_c.post(f"/admin/lop-hoc-phan/{lhp_retake_id}/retake", data={"ma_sv": "HVDEMO01"})

    # Check cumulative while retake is incomplete: still 6.10 (8.35 and 3.85)
    html_before_retake_grade = sv1_c.get("/reports/student").get_data(as_text=True)
    assert "6.10" in html_before_retake_grade

    # Now enter passing grade (7.0, 7.0, 7.0 => 7.00) on retake -> cumulative becomes (8.35*3 + 7.00*3)/6 = 7.68!
    gv2_c = app_p05.test_client()
    _login_and_activate(gv2_c, "GVDEMO02", "GVDEMO02", "Lecturer2Pass@2026")
    conn = open_connection(app_p05.config["DATABASE_PATH"])
    kq_retake_id = conn.execute(
        "SELECT id FROM ket_qua_hoc_tap WHERE lop_hoc_phan_id = ? AND sinh_vien_id = ?",
        (lhp_retake_id, sv1_id),
    ).fetchone()["id"]
    conn.close()

    gv2_c.post(
        f"/lecturer/courses/{lhp_retake_id}/grades",
        data={
            "kq_ids": [str(kq_retake_id)],
            f"cc_{kq_retake_id}": "7.0",
            f"gk_{kq_retake_id}": "7.0",
            f"ck_{kq_retake_id}": "7.0",
        },
    )
    html_after_retake_grade = sv1_c.get("/reports/student").get_data(as_text=True)
    assert "7.68" in html_after_retake_grade

    # D42: transcript reads did not generate audit entries
    conn = open_connection(app_p05.config["DATABASE_PATH"])
    read_logs = conn.execute(
        "SELECT * FROM nhat_ky_he_thong WHERE action LIKE '%TRANSCRIPT%' OR action LIKE '%READ%'"
    ).fetchall()
    assert len(read_logs) == 0
    conn.close()
