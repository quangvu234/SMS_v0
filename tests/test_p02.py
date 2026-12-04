from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import seed_service


@pytest.fixture()
def app_p02(tmp_path: Path):
    db_file = tmp_path / "p02.db"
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


def _login(client, username: str, password: str):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


def test_account_management_and_authorization(app_p02):
    admin_client = app_p02.test_client()
    r = _login(admin_client, "demo_admin", "AdminTestPassword123")
    assert r.status_code == 302

    # Non-admin cannot access /admin/accounts
    gv_client = app_p02.test_client()
    _login(gv_client, "GVDEMO01", "GVDEMO01")
    gv_client.post(
        "/change-password",
        data={
            "current_password": "GVDEMO01",
            "new_password": "LecturerPass@2026",
            "confirm_password": "LecturerPass@2026",
        },
    )
    assert gv_client.get("/admin/accounts").status_code == 403

    # Lecturer can view own read-only profile
    prof = gv_client.get("/profile")
    assert prof.status_code == 200
    assert "GVDEMO01" in prof.get_data(as_text=True)

    # Admin deactivates GVDEMO01 -> existing session immediately rejected
    conn = open_connection(app_p02.config["DATABASE_PATH"])
    gv_acc_id = conn.execute(
        "SELECT id FROM tai_khoan WHERE username = 'GVDEMO01'"
    ).fetchone()["id"]
    admin_acc_id = conn.execute(
        "SELECT id FROM tai_khoan WHERE username = 'demo_admin'"
    ).fetchone()["id"]
    conn.close()

    resp = admin_client.post(
        f"/admin/accounts/{gv_acc_id}/deactivate", follow_redirects=True
    )
    assert resp.status_code == 200
    assert "Đã vô hiệu hóa" in resp.get_data(as_text=True)

    # GV's existing session is kicked out on next request
    r_kicked = gv_client.get("/profile", follow_redirects=False)
    assert r_kicked.status_code == 302
    assert "/login" in r_kicked.headers["Location"]

    # Admin cannot deactivate the single ADMIN account
    r_admin_deact = admin_client.post(
        f"/admin/accounts/{admin_acc_id}/deactivate", follow_redirects=True
    )
    assert "Không thể vô hiệu hóa" in r_admin_deact.get_data(as_text=True)

    # Reactivate + reset password -> forces change password
    admin_client.post(f"/admin/accounts/{gv_acc_id}/activate")
    admin_client.post(f"/admin/accounts/{gv_acc_id}/reset-password")
    r_login_reset = _login(gv_client, "GVDEMO01", "GVDEMO01")
    assert r_login_reset.status_code == 302
    assert "/change-password" in r_login_reset.headers["Location"]


def test_catalog_and_profile_rules(app_p02):
    client = app_p02.test_client()
    _login(client, "demo_admin", "AdminTestPassword123")

    # Create future cohort K2028 + future HK1 2028-2029 + class K28-KTPM
    r = client.post(
        "/admin/khoa-tuyen-sinh/create",
        data={
            "ma_khoa_ts": "K2028",
            "ten_khoa_ts": "Khóa tuyển sinh 2028",
            "nam_nhap_hoc": "2028",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200

    r = client.post(
        "/admin/hoc-ky/create",
        data={
            "nam_bat_dau": "2028",
            "so_hoc_ky": "1",
            "ngay_bat_dau": "2028-09-01",
            "ngay_ket_thuc": "2029-01-15",
            "han_khoa_diem": "2029-01-30T23:59",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200

    conn = open_connection(app_p02.config["DATABASE_PATH"])
    cn_id = conn.execute("SELECT id FROM chuyen_nganh WHERE ma_cn = 'KTPM'").fetchone()["id"]
    kts28_id = conn.execute("SELECT id FROM khoa_tuyen_sinh WHERE ma_khoa_ts = 'K2028'").fetchone()["id"]
    k25_lop_id = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K25-KTPM'").fetchone()["id"]
    conn.close()

    r = client.post(
        "/admin/lop-chuyen-nganh/create",
        data={
            "ma_lop": "K28-KTPM",
            "ten_lop": "Lớp K28 Kỹ thuật phần mềm",
            "chuyen_nganh_id": str(cn_id),
            "khoa_ts_id": str(kts28_id),
        },
        follow_redirects=True,
    )
    assert r.status_code == 200

    # Duplicate (chuyen_nganh, khoa_ts) pair rejected (D01)
    r_dup = client.post(
        "/admin/lop-chuyen-nganh/create",
        data={
            "ma_lop": "K28-KTPM-2",
            "ten_lop": "Trùng cặp",
            "chuyen_nganh_id": str(cn_id),
            "khoa_ts_id": str(kts28_id),
        },
    )
    assert r_dup.status_code == 409

    # Reject adding student to K25-KTPM (HK1 2025 already started)
    r_late = client.post(
        "/admin/sinh-vien/create",
        data={
            "ma_sv": "HVLATE01",
            "ho_ten": "Học viên Trễ",
            "ngay_sinh": "2007-01-01",
            "gioi_tinh": "Nam",
            "lop_cn_id": str(k25_lop_id),
            "trang_thai": "DANG_HOC",
        },
    )
    assert r_late.status_code == 409

    conn = open_connection(app_p02.config["DATABASE_PATH"])
    k28_lop_id = conn.execute("SELECT id FROM lop_chuyen_nganh WHERE ma_lop = 'K28-KTPM'").fetchone()["id"]
    conn.close()

    # Adding student to K28-KTPM succeeds + creates account + audit
    r_ok = client.post(
        "/admin/sinh-vien/create",
        data={
            "ma_sv": "HV28001",
            "ho_ten": "Học viên K28 01",
            "ngay_sinh": "2010-05-01",
            "gioi_tinh": "Nữ",
            "email": "hv28001@example.invalid",
            "lop_cn_id": str(k28_lop_id),
            "trang_thai": "DANG_HOC",
        },
        follow_redirects=True,
    )
    assert r_ok.status_code == 200

    conn = open_connection(app_p02.config["DATABASE_PATH"])
    sv28_id = conn.execute("SELECT id FROM sinh_vien WHERE ma_sv = 'HV28001'").fetchone()["id"]
    sv01_id = conn.execute("SELECT id FROM sinh_vien WHERE ma_sv = 'HVDEMO01'").fetchone()["id"]
    conn.close()

    # Delete student WITHOUT enrollment succeeds AND preserves audit log
    r_del_ok = client.post(f"/admin/sinh-vien/{sv28_id}/delete", follow_redirects=True)
    assert r_del_ok.status_code == 200

    conn = open_connection(app_p02.config["DATABASE_PATH"])
    assert conn.execute("SELECT 1 FROM sinh_vien WHERE id = ?", (sv28_id,)).fetchone() is None
    assert conn.execute("SELECT 1 FROM tai_khoan WHERE username = 'HV28001'").fetchone() is None
    audit_row = conn.execute(
        "SELECT * FROM nhat_ky_he_thong WHERE action = 'XOA_HO_SO_HOC_VIEN' AND target_code_snapshot = 'HV28001'"
    ).fetchone()
    assert audit_row is not None
    conn.close()

    # Delete student WITH enrollment is blocked (BRL-05)
    r_del_blocked = client.post(f"/admin/sinh-vien/{sv01_id}/delete", follow_redirects=True)
    assert "không thể xóa" in r_del_blocked.get_data(as_text=True)

    # Credit update on mon_hoc preserves LHP snapshot (D23)
    conn = open_connection(app_p02.config["DATABASE_PATH"])
    mon_it101 = conn.execute("SELECT * FROM mon_hoc WHERE ma_mon = 'IT101'").fetchone()
    lhp_snap_before = conn.execute(
        "SELECT so_tin_chi_snapshot FROM lop_hoc_phan WHERE ma_lhp = 'LHP-25HK1-IT101'"
    ).fetchone()["so_tin_chi_snapshot"]
    conn.close()

    client.post(
        f"/admin/mon-hoc/{mon_it101['id']}/edit",
        data={"ma_mon": "IT101", "ten_mon": "Nhập môn Lập trình", "so_tin_chi": "4"},
    )
    conn = open_connection(app_p02.config["DATABASE_PATH"])
    lhp_snap_after = conn.execute(
        "SELECT so_tin_chi_snapshot FROM lop_hoc_phan WHERE ma_lhp = 'LHP-25HK1-IT101'"
    ).fetchone()["so_tin_chi_snapshot"]
    assert lhp_snap_before == lhp_snap_after == 3
    conn.close()
