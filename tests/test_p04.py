from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import grade_service, seed_service


@pytest.fixture()
def app_p04(tmp_path: Path):
    db_file = tmp_path / "p04.db"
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


def test_grade_entry_validation_and_locking(app_p04):
    admin_c = app_p04.test_client()
    _login_and_activate(admin_c, "demo_admin", "AdminTestPassword123")

    gv1_c = app_p04.test_client()
    _login_and_activate(gv1_c, "GVDEMO01", "GVDEMO01", "Lecturer1Pass@2026")

    gv2_c = app_p04.test_client()
    _login_and_activate(gv2_c, "GVDEMO02", "GVDEMO02", "Lecturer2Pass@2026")

    conn = open_connection(app_p04.config["DATABASE_PATH"])
    lhp = conn.execute("SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK1-BA101'").fetchone()
    lhp_id = lhp["id"]
    rows = conn.execute(
        """
        SELECT kq.*, sv.ma_sv FROM ket_qua_hoc_tap kq
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        WHERE kq.lop_hoc_phan_id = ?
        ORDER BY sv.ma_sv
        """,
        (lhp_id,),
    ).fetchall()
    by_sv = {r["ma_sv"]: r for r in rows}
    conn.close()

    # Admin cannot enter grades directly (403)
    assert admin_c.post(f"/lecturer/courses/{lhp_id}/grades", data={}).status_code == 403
    # GVDEMO02 cannot enter grades for GVDEMO01's course (403)
    r_idor = gv2_c.post(
        f"/lecturer/courses/{lhp_id}/grades",
        data={"kq_ids": [str(by_sv["HVDEMO01"]["id"])], f"ck_{by_sv['HVDEMO01']['id']}": "8.0"},
        follow_redirects=True,
    )
    assert "chỉ được nhập điểm" in r_idor.get_data(as_text=True) or r_idor.status_code == 403

    # Invalid decimal (7.25) rolls back entire batch (no partial update!)
    r_bad = gv1_c.post(
        f"/lecturer/courses/{lhp_id}/grades",
        data={
            "kq_ids": [str(by_sv["HVDEMO01"]["id"]), str(by_sv["HVDEMO03"]["id"])],
            f"cc_{by_sv['HVDEMO01']['id']}": "8.0",
            f"gk_{by_sv['HVDEMO01']['id']}": "7.5",
            f"ck_{by_sv['HVDEMO01']['id']}": "9.0",
            f"cc_{by_sv['HVDEMO03']['id']}": "7.0",
            f"gk_{by_sv['HVDEMO03']['id']}": "7.25",
            f"ck_{by_sv['HVDEMO03']['id']}": "",
        },
        follow_redirects=True,
    )
    assert "tối đa 1 chữ số thập phân" in r_bad.get_data(as_text=True)

    conn = open_connection(app_p04.config["DATABASE_PATH"])
    hv1_after_bad = conn.execute(
        "SELECT diem_ck_10 FROM ket_qua_hoc_tap WHERE id = ?", (by_sv["HVDEMO01"]["id"],)
    ).fetchone()
    assert hv1_after_bad["diem_ck_10"] is None  # Batch rolled back completely!
    conn.close()

    # Valid save: 8.5, 7.5, 8.2 -> 8.02 (Giỏi, Đạt)
    r_ok = gv1_c.post(
        f"/lecturer/courses/{lhp_id}/grades",
        data={
            "kq_ids": [str(by_sv["HVDEMO01"]["id"]), str(by_sv["HVDEMO09"]["id"])],
            f"cc_{by_sv['HVDEMO01']['id']}": "8.5",
            f"gk_{by_sv['HVDEMO01']['id']}": "7.5",
            f"ck_{by_sv['HVDEMO01']['id']}": "8.2",
            f"cc_{by_sv['HVDEMO09']['id']}": "5",
            f"gk_{by_sv['HVDEMO09']['id']}": "5",
            f"ck_{by_sv['HVDEMO09']['id']}": "4.9",
        },
        follow_redirects=True,
    )
    assert "Đã lưu điểm cho 2 học viên" in r_ok.get_data(as_text=True)

    conn = open_connection(app_p04.config["DATABASE_PATH"])
    kq1 = conn.execute("SELECT * FROM ket_qua_hoc_tap WHERE id = ?", (by_sv["HVDEMO01"]["id"],)).fetchone()
    kq9 = conn.execute("SELECT * FROM ket_qua_hoc_tap WHERE id = ?", (by_sv["HVDEMO09"]["id"],)).fetchone()
    assert kq1["diem_tk_100"] == 802
    assert kq1["xep_loai"] == "GIOI"
    assert kq1["dat"] == 1
    assert kq9["diem_tk_100"] == 494
    assert kq9["xep_loai"] == "YEU"
    assert kq9["dat"] == 0
    conn.close()

    # Student HVDEMO01 sees grade immediately before lock (D09)
    sv_c = app_p04.test_client()
    _login_and_activate(sv_c, "HVDEMO01", "HVDEMO01", "Student1Pass@2026")
    sv_html = sv_c.get("/student/courses").get_data(as_text=True)
    assert "8.02" in sv_html

    # Manual lock by Admin sets missing grades (HVDEMO03 has NULL GK/CK) -> 0
    r_lock = admin_c.post(f"/admin/lop-hoc-phan/{lhp_id}/lock", follow_redirects=True)
    assert "Đã khóa bảng điểm vĩnh viễn" in r_lock.get_data(as_text=True)

    conn = open_connection(app_p04.config["DATABASE_PATH"])
    kq3 = conn.execute("SELECT * FROM ket_qua_hoc_tap WHERE id = ?", (by_sv["HVDEMO03"]["id"],)).fetchone()
    assert kq3["diem_cc_10"] == 70
    assert kq3["diem_gk_10"] == 0
    assert kq3["diem_ck_10"] == 0
    assert kq3["diem_tk_100"] == 70
    conn.close()

    # Lecturer cannot save directly after lock
    r_after_lock = gv1_c.post(
        f"/lecturer/courses/{lhp_id}/grades",
        data={"kq_ids": [str(by_sv["HVDEMO03"]["id"])], f"ck_{by_sv['HVDEMO03']['id']}": "7.0"},
        follow_redirects=True,
    )
    assert "đã khóa" in r_after_lock.get_data(as_text=True).lower()


def test_auto_lock_idempotency_and_grade_edit_requests(app_p04):
    admin_c = app_p04.test_client()
    _login_and_activate(admin_c, "demo_admin", "AdminTestPassword123")

    gv2_c = app_p04.test_client()
    _login_and_activate(gv2_c, "GVDEMO02", "GVDEMO02", "Lecturer2Pass@2026")

    # Enroll HVDEMO01 retake into K2026 IT102 first so we can verify A-03 warning!
    conn = open_connection(app_p04.config["DATABASE_PATH"])
    mon_it102 = conn.execute("SELECT id FROM mon_hoc WHERE ma_mon = 'IT102'").fetchone()["id"]
    hk_26_2 = conn.execute("SELECT id FROM hoc_ky WHERE nam_bat_dau = 2026 AND so_hoc_ky = 2").fetchone()["id"]
    gv2_id = conn.execute("SELECT id FROM giang_vien WHERE ma_gv = 'GVDEMO02'").fetchone()["id"]
    k26_ktpm = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K26-KTPM'").fetchone()["id"]
    kq_old_hv1 = conn.execute(
        """
        SELECT kq.id FROM ket_qua_hoc_tap kq
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        WHERE lhp.ma_lhp = 'LHP-25HK2-IT102' AND sv.ma_sv = 'HVDEMO01'
        """
    ).fetchone()["id"]
    conn.close()

    admin_c.post(
        "/admin/lop-hoc-phan/create",
        data={
            "ma_lhp": "LHP-26HK2-IT102-K26",
            "mon_hoc_id": str(mon_it102),
            "hoc_ky_id": str(hk_26_2),
            "giang_vien_id": str(gv2_id),
            "lop_cn_ids": [str(k26_ktpm)],
        },
    )
    conn = open_connection(app_p04.config["DATABASE_PATH"])
    lhp_retake_id = conn.execute(
        "SELECT id FROM lop_hoc_phan WHERE ma_lhp = 'LHP-26HK2-IT102-K26'"
    ).fetchone()["id"]
    conn.close()
    admin_c.post(f"/admin/lop-hoc-phan/{lhp_retake_id}/retake", data={"ma_sv": "HVDEMO01"})

    # Test auto-lock idempotency on past-deadline LHP: set 2026 HK1 deadline to past in DB (after ngay_bat_dau 2026-09-01)
    conn = open_connection(app_p04.config["DATABASE_PATH"])
    conn.execute(
        "UPDATE hoc_ky SET han_khoa_diem = '2026-10-01T00:00:00Z' WHERE nam_bat_dau = 2026 AND so_hoc_ky = 1"
    )
    res1 = grade_service.lock_due_courses(conn)
    res2 = grade_service.lock_due_courses(conn)
    assert res1["locked_courses"] >= 1
    assert res2["locked_courses"] == 0
    assert res2["zeroed_records"] == 0
    conn.close()

    # Lecturer GVDEMO02 submits grade edit request for locked HVDEMO01 IT102 (from 4.0,3.5,4.0 to CK=7.5 -> ĐTK=5.95 Đạt)
    r_req = gv2_c.post(
        f"/lecturer/results/{kq_old_hv1}/request-edit",
        data={"new_cc": "", "new_gk": "", "new_ck": "7.5", "ly_do": "Phúc khảo bài thi cuối kỳ"},
        follow_redirects=True,
    )
    assert r_req.status_code == 200

    # Duplicate pending request blocked (BRL-19)
    r_req_dup = gv2_c.post(
        f"/lecturer/results/{kq_old_hv1}/request-edit",
        data={"new_cc": "8.0", "ly_do": "Gửi trùng"},
    )
    assert r_req_dup.status_code == 409

    conn = open_connection(app_p04.config["DATABASE_PATH"])
    req_id = conn.execute(
        "SELECT id FROM yeu_cau_sua_diem WHERE ket_qua_id = ? AND trang_thai = 'CHO_DUYET'",
        (kq_old_hv1,),
    ).fetchone()["id"]
    conn.close()

    # Lecturer cannot approve own request (403)
    assert gv2_c.post(f"/admin/grade-requests/{req_id}/approve").status_code == 403

    # Admin approves -> updates grade, keeps retake record, emits A-03 warning!
    r_app = admin_c.post(f"/admin/grade-requests/{req_id}/approve", follow_redirects=True)
    html_app = r_app.get_data(as_text=True)
    assert "Đã duyệt yêu cầu sửa điểm" in html_app
    assert "A-03" in html_app

    conn = open_connection(app_p04.config["DATABASE_PATH"])
    updated_kq = conn.execute("SELECT * FROM ket_qua_hoc_tap WHERE id = ?", (kq_old_hv1,)).fetchone()
    assert updated_kq["diem_ck_10"] == 75
    assert updated_kq["diem_tk_100"] == 40 + 3 * 35 + 6 * 75  # 595 = 5.95
    assert updated_kq["dat"] == 1
    # Double-approve is blocked
    r_app2 = admin_c.post(f"/admin/grade-requests/{req_id}/approve", follow_redirects=True)
    assert "đã được xử lý" in r_app2.get_data(as_text=True)
    conn.close()
