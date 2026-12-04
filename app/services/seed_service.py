from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import ValidationError
from app.repositories import (
    account_repository,
    catalog_repository,
    course_repository,
    enrollment_repository,
    grade_repository,
    grade_request_repository,
    profile_repository,
)
from app.security import hash_password, system_actor
from app.services import audit_service
from app.time_utils import local_date_end_to_utc_iso, utc_now_iso


def ensure_admin_account(
    conn: sqlite3.Connection,
    username: str,
    password: str,
) -> bool:
    """Tạo tài khoản Admin duy nhất nếu chưa tồn tại. Trả về True nếu tạo mới."""
    if account_repository.get_admin(conn) is not None:
        return False
    clean_user = (username or "").strip()
    if not clean_user or not password:
        raise ValidationError("Cần cung cấp tên đăng nhập và mật khẩu Admin hợp lệ.")
    if len(password) < 8:
        raise ValidationError("Mật khẩu Admin phải có ít nhất 8 ký tự.")
    now_iso = utc_now_iso()
    pw_hash = hash_password(password)
    with transaction(conn):
        if account_repository.get_admin(conn) is not None:
            return False
        account_repository.create_account(
            conn,
            username=clean_user,
            password_hash=pw_hash,
            role="ADMIN",
            sinh_vien_id=None,
            giang_vien_id=None,
            is_active=1,
            must_change_password=0,
            now_iso=now_iso,
        )
    return True


def seed_demo_data(
    conn: sqlite3.Connection,
    *,
    admin_username: str,
    admin_password: str | None,
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> dict[str, int]:
    """
    Tạo dữ liệu giả lập chuẩn P01 (idempotent: có thể gọi lại nhiều lần không trùng, không ghi đè).
    Bao gồm fixture lịch sử riêng cho học kỳ trước và học kỳ hiện tại.
    """
    summary = {
        "admin_created": 0,
        "khoa_created": 0,
        "chuyen_nganh_created": 0,
        "khoa_ts_created": 0,
        "lop_cn_created": 0,
        "mon_hoc_created": 0,
        "hoc_ky_created": 0,
        "giang_vien_created": 0,
        "sinh_vien_created": 0,
        "lop_hoc_phan_created": 0,
    }

    if account_repository.get_admin(conn) is None:
        if not admin_password:
            raise ValidationError(
                "Chưa có tài khoản Admin. Vui lòng thiết lập DEMO_ADMIN_PASSWORD hoặc nhập qua CLI."
            )
        if ensure_admin_account(conn, admin_username, admin_password):
            summary["admin_created"] = 1

    now_iso = utc_now_iso()
    sys_actor = system_actor()

    with transaction(conn):
        # 1. Khoa (3 khoa)
        khoa_defs = [
            ("CNTT", "Công nghệ thông tin"),
            ("KT", "Kinh tế và Quản lý"),
            ("NN", "Ngoại ngữ"),
        ]
        khoa_ids: dict[str, int] = {}
        for ma, ten in khoa_defs:
            existing = catalog_repository.get_khoa_by_code(conn, ma)
            if existing:
                khoa_ids[ma] = int(existing["id"])
            else:
                khoa_ids[ma] = catalog_repository.create_khoa(conn, ma, ten, now_iso)
                summary["khoa_created"] += 1

        # 2. Chuyên ngành (4 chuyên ngành)
        cn_defs = [
            ("KTPM", "Kỹ thuật phần mềm", "CNTT"),
            ("HTTT", "Hệ thống thông tin", "CNTT"),
            ("QTKD", "Quản trị kinh doanh", "KT"),
            ("NNA", "Ngôn ngữ Anh", "NN"),
        ]
        cn_ids: dict[str, int] = {}
        for ma, ten, ma_khoa in cn_defs:
            existing = catalog_repository.get_chuyen_nganh_by_code(conn, ma)
            if existing:
                cn_ids[ma] = int(existing["id"])
            else:
                cn_ids[ma] = catalog_repository.create_chuyen_nganh(
                    conn, ma, ten, khoa_ids[ma_khoa], now_iso
                )
                summary["chuyen_nganh_created"] += 1

        # 3. Khóa tuyển sinh (2 khóa)
        kts_defs = [
            ("K2025", "Khóa tuyển sinh 2025", 2025),
            ("K2026", "Khóa tuyển sinh 2026", 2026),
        ]
        kts_ids: dict[str, int] = {}
        for ma, ten, nam in kts_defs:
            existing = catalog_repository.get_khoa_ts_by_code(conn, ma)
            if existing:
                kts_ids[ma] = int(existing["id"])
            else:
                kts_ids[ma] = catalog_repository.create_khoa_tuyen_sinh(
                    conn, ma, ten, nam, now_iso
                )
                summary["khoa_ts_created"] += 1

        # 4. Lớp chuyên ngành (6 lớp)
        lop_defs = [
            ("K25-KTPM", "Lớp K25 Kỹ thuật phần mềm", "KTPM", "K2025"),
            ("K25-HTTT", "Lớp K25 Hệ thống thông tin", "HTTT", "K2025"),
            ("K25-QTKD", "Lớp K25 Quản trị kinh doanh", "QTKD", "K2025"),
            ("K26-KTPM", "Lớp K26 Kỹ thuật phần mềm", "KTPM", "K2026"),
            ("K26-HTTT", "Lớp K26 Hệ thống thông tin", "HTTT", "K2026"),
            ("K26-NNA", "Lớp K26 Ngôn ngữ Anh", "NNA", "K2026"),
        ]
        lop_ids: dict[str, int] = {}
        for ma, ten, ma_cn, ma_kts in lop_defs:
            existing = catalog_repository.get_lop_cn_by_code(conn, ma)
            if existing:
                lop_ids[ma] = int(existing["id"])
            else:
                lop_ids[ma] = catalog_repository.create_lop_chuyen_nganh(
                    conn, ma, ten, cn_ids[ma_cn], kts_ids[ma_kts], now_iso
                )
                summary["lop_cn_created"] += 1

        # 5. Môn học (4 môn)
        mon_defs = [
            ("IT101", "Nhập môn Lập trình", 3),
            ("IT102", "Cơ sở dữ liệu", 3),
            ("BA101", "Nguyên lý Quản trị", 2),
            ("EN101", "Tiếng Anh học thuật 1", 3),
        ]
        mon_ids: dict[str, int] = {}
        mon_credits: dict[str, int] = {}
        for ma, ten, tc in mon_defs:
            existing = catalog_repository.get_mon_hoc_by_code(conn, ma)
            if existing:
                mon_ids[ma] = int(existing["id"])
                mon_credits[ma] = int(existing["so_tin_chi"])
            else:
                mon_ids[ma] = catalog_repository.create_mon_hoc(conn, ma, ten, tc, now_iso)
                mon_credits[ma] = tc
                summary["mon_hoc_created"] += 1

        # 6. Học kỳ (trước và hiện tại)
        hk_defs = [
            (2025, 1, "2025-09-01", "2026-01-15", "2026-01-30"),
            (2025, 2, "2026-02-01", "2026-06-15", "2026-06-30"),
            (2026, 1, "2026-09-01", "2027-01-15", "2027-01-30"),
            (2026, 2, "2027-02-01", "2027-06-15", "2027-06-30"),
        ]
        hk_ids: dict[tuple[int, int], int] = {}
        for nam, ky, bd, kt, han_date in hk_defs:
            existing = catalog_repository.get_hoc_ky_by_year_term(conn, nam, ky)
            if existing:
                hk_ids[(nam, ky)] = int(existing["id"])
            else:
                han_utc = local_date_end_to_utc_iso(han_date, tz_name)
                hk_ids[(nam, ky)] = catalog_repository.create_hoc_ky(
                    conn, nam, ky, bd, kt, han_utc, now_iso
                )
                summary["hoc_ky_created"] += 1

        # 7. Giảng viên (4 giảng viên)
        gv_defs = [
            ("GVDEMO01", "Giảng viên Demo 01", "CNTT", "gvdemo01@example.invalid", "0900000001", "Thạc sĩ"),
            ("GVDEMO02", "Giảng viên Demo 02", "CNTT", "gvdemo02@example.invalid", "0900000002", "Tiến sĩ"),
            ("GVDEMO03", "Giảng viên Demo 03", "KT", "gvdemo03@example.invalid", "0900000003", "Thạc sĩ"),
            ("GVDEMO04", "Giảng viên Demo 04", "NN", "gvdemo04@example.invalid", "0900000004", "Thạc sĩ"),
        ]
        gv_ids: dict[str, int] = {}
        for ma, ten, ma_khoa, email, sdt, hoc_vi in gv_defs:
            existing = profile_repository.get_giang_vien_by_code(conn, ma)
            if existing:
                gv_ids[ma] = int(existing["id"])
            else:
                gv_id = profile_repository.create_giang_vien(
                    conn,
                    ma_gv=ma,
                    ho_ten=ten,
                    khoa_id=khoa_ids[ma_khoa],
                    email=email,
                    sdt=sdt,
                    hoc_vi=hoc_vi,
                    now_iso=now_iso,
                )
                gv_ids[ma] = gv_id
                if account_repository.get_by_username(conn, ma) is None:
                    account_repository.create_account(
                        conn,
                        username=ma,
                        password_hash=hash_password(ma),
                        role="LECTURER",
                        sinh_vien_id=None,
                        giang_vien_id=gv_id,
                        is_active=1,
                        must_change_password=1,
                        now_iso=now_iso,
                    )
                summary["giang_vien_created"] += 1

        # 8. Học viên (20 học viên giả lập)
        sv_specs: list[tuple[str, str, str, str, str, str]] = [
            ("HVDEMO01", "Học viên Demo 01", "2007-03-15", "Nam", "K25-KTPM", "DANG_HOC"),
            ("HVDEMO02", "Học viên Demo 02", "2007-05-20", "Nữ", "K25-KTPM", "DANG_HOC"),
            ("HVDEMO03", "Học viên Demo 03", "2007-07-10", "Nam", "K25-KTPM", "DANG_HOC"),
            ("HVDEMO04", "Học viên Demo 04", "2007-09-12", "Nữ", "K25-KTPM", "DANG_HOC"),
            ("HVDEMO05", "Học viên Demo 05", "2007-02-18", "Nam", "K25-HTTT", "DANG_HOC"),
            ("HVDEMO06", "Học viên Demo 06", "2007-04-22", "Nữ", "K25-HTTT", "DANG_HOC"),
            ("HVDEMO07", "Học viên Demo 07", "2007-08-05", "Nam", "K25-HTTT", "DANG_HOC"),
            ("HVDEMO08", "Học viên Demo 08", "2007-11-11", "Nữ", "K25-QTKD", "DANG_HOC"),
            ("HVDEMO09", "Học viên Demo 09", "2007-06-30", "Nam", "K25-QTKD", "DANG_HOC"),
            ("HVDEMO10", "Học viên Demo 10", "2007-12-01", "Nữ", "K25-QTKD", "THOI_HOC"),
            ("HVDEMO11", "Học viên Demo 11", "2008-01-14", "Nam", "K26-KTPM", "DANG_HOC"),
            ("HVDEMO12", "Học viên Demo 12", "2008-03-25", "Nữ", "K26-KTPM", "DANG_HOC"),
            ("HVDEMO13", "Học viên Demo 13", "2008-05-09", "Nam", "K26-KTPM", "DANG_HOC"),
            ("HVDEMO14", "Học viên Demo 14", "2008-07-19", "Nữ", "K26-HTTT", "DANG_HOC"),
            ("HVDEMO15", "Học viên Demo 15", "2008-08-21", "Nam", "K26-HTTT", "DANG_HOC"),
            ("HVDEMO16", "Học viên Demo 16", "2008-10-03", "Nữ", "K26-HTTT", "DANG_HOC"),
            ("HVDEMO17", "Học viên Demo 17", "2008-02-28", "Nam", "K26-NNA", "DANG_HOC"),
            ("HVDEMO18", "Học viên Demo 18", "2008-04-16", "Nữ", "K26-NNA", "DANG_HOC"),
            ("HVDEMO19", "Học viên Demo 19", "2008-09-27", "Nam", "K26-NNA", "DANG_HOC"),
            ("HVDEMO20", "Học viên Demo 20", "2008-11-08", "Nữ", "K26-NNA", "DANG_HOC"),
        ]
        sv_ids: dict[str, int] = {}
        for idx, (ma, ten, dob, gt, ma_lop, trang_thai) in enumerate(sv_specs, start=1):
            existing = profile_repository.get_sinh_vien_by_code(conn, ma)
            if existing:
                sv_ids[ma] = int(existing["id"])
            else:
                sv_id = profile_repository.create_sinh_vien(
                    conn,
                    ma_sv=ma,
                    ho_ten=ten,
                    ngay_sinh=dob,
                    gioi_tinh=gt,
                    email=f"{ma.lower()}@example.invalid",
                    sdt=f"09100000{idx:02d}",
                    que_quan="Hà Nội" if idx % 2 == 1 else "Đà Nẵng",
                    lop_cn_id=lop_ids[ma_lop],
                    trang_thai=trang_thai,
                    now_iso=now_iso,
                )
                sv_ids[ma] = sv_id
                if account_repository.get_by_username(conn, ma) is None:
                    account_repository.create_account(
                        conn,
                        username=ma,
                        password_hash=hash_password(ma),
                        role="STUDENT",
                        sinh_vien_id=sv_id,
                        giang_vien_id=None,
                        is_active=1,
                        must_change_password=1,
                        now_iso=now_iso,
                    )
                summary["sinh_vien_created"] += 1

        # 9. Lớp học phần fixture lịch sử và hiện tại
        def ensure_lhp(
            ma_lhp: str,
            ma_mon: str,
            hk_key: tuple[int, int],
            ma_gv: str,
            ma_kts: str,
            lop_codes: list[str],
            student_codes: list[str],
            grades_by_sv: dict[str, tuple[int | None, int | None, int | None]],
            lock_at: str | None = None,
        ) -> None:
            if course_repository.get_by_code(conn, ma_lhp) is not None:
                return
            mon_id = mon_ids[ma_mon]
            hk_id = hk_ids[hk_key]
            lhp_id = course_repository.create_lop_hoc_phan(
                conn,
                ma_lhp=ma_lhp,
                mon_hoc_id=mon_id,
                hoc_ky_id=hk_id,
                giang_vien_id=gv_ids[ma_gv],
                khoa_ts_id=kts_ids[ma_kts],
                so_tin_chi_snapshot=mon_credits[ma_mon],
                now_iso=now_iso,
            )
            for lc in lop_codes:
                course_repository.attach_lop_cn(conn, lhp_id, lop_ids[lc])

            for svc in student_codes:
                kq_id = enrollment_repository.create_enrollment(
                    conn,
                    lop_hoc_phan_id=lhp_id,
                    mon_hoc_id=mon_id,
                    hoc_ky_id=hk_id,
                    sinh_vien_id=sv_ids[svc],
                    nguon_ghi_danh="AUTO",
                    now_iso=now_iso,
                )
                cc, gk, ck = grades_by_sv.get(svc, (None, None, None))
                if cc is not None or gk is not None or ck is not None:
                    grade_repository.update_scores(
                        conn, kq_id, diem_cc_10=cc, diem_gk_10=gk, diem_ck_10=ck, now_iso=now_iso
                    )
                    grade_repository.insert_grade_history(
                        conn,
                        ket_qua_id=kq_id,
                        yeu_cau_id=None,
                        actor_account_id=None,
                        actor_username_snapshot=ma_gv,
                        actor_kind="USER",
                        old_diem_cc_10=None,
                        old_diem_gk_10=None,
                        old_diem_ck_10=None,
                        new_diem_cc_10=cc,
                        new_diem_gk_10=gk,
                        new_diem_ck_10=ck,
                        nguon_thay_doi="NHAP_DIEM",
                        ghi_chu="Dữ liệu điểm mẫu khởi tạo.",
                        created_at=now_iso,
                    )

            if lock_at:
                course_repository.mark_locked(
                    conn, lhp_id, ngay_khoa=lock_at, nguon_khoa="TU_DONG"
                )
            summary["lop_hoc_phan_created"] += 1

        # Kỳ trước 2025-2026 HK1 (đã khóa)
        ensure_lhp(
            "LHP-25HK1-IT101",
            "IT101",
            (2025, 1),
            "GVDEMO01",
            "K2025",
            ["K25-KTPM", "K25-HTTT"],
            ["HVDEMO01", "HVDEMO02", "HVDEMO03", "HVDEMO04", "HVDEMO05", "HVDEMO06", "HVDEMO07"],
            {
                "HVDEMO01": (85, 80, 85),  # 8.35 Đạt
                "HVDEMO02": (90, 90, 95),  # 9.30 Đạt
                "HVDEMO03": (70, 65, 70),  # 6.85 Đạt
                "HVDEMO04": (80, 75, 80),  # 7.85 Đạt
                "HVDEMO05": (60, 55, 60),  # 5.85 Đạt
                "HVDEMO06": (85, 85, 90),  # 8.80 Đạt
                "HVDEMO07": (50, 50, 50),  # 5.00 Đạt
            },
            lock_at="2026-01-31T00:00:00Z",
        )

        # Kỳ trước 2025-2026 HK2 (đã khóa, có HVDEMO01 chưa đạt IT102)
        ensure_lhp(
            "LHP-25HK2-IT102",
            "IT102",
            (2025, 2),
            "GVDEMO02",
            "K2025",
            ["K25-KTPM", "K25-HTTT"],
            ["HVDEMO01", "HVDEMO02", "HVDEMO03", "HVDEMO04", "HVDEMO05", "HVDEMO06", "HVDEMO07"],
            {
                "HVDEMO01": (40, 35, 40),  # 3.85 Chưa đạt!
                "HVDEMO02": (70, 75, 80),  # 7.75 Đạt
                "HVDEMO03": (60, 65, 70),  # 6.75 Đạt
                "HVDEMO04": (80, 80, 85),  # 8.30 Đạt
                "HVDEMO05": (45, 40, 40),  # 4.05 Chưa đạt!
                "HVDEMO06": (90, 85, 90),  # 8.85 Đạt
                "HVDEMO07": (70, 60, 65),  # 6.40 Đạt
            },
            lock_at="2026-07-01T00:00:00Z",
        )

        # Kỳ hiện tại 2026-2027 HK1 (chưa khóa, có điểm đủ và điểm thiếu)
        ensure_lhp(
            "LHP-26HK1-BA101",
            "BA101",
            (2026, 1),
            "GVDEMO01",
            "K2025",
            ["K25-KTPM", "K25-QTKD"],
            ["HVDEMO01", "HVDEMO02", "HVDEMO03", "HVDEMO04", "HVDEMO08", "HVDEMO09"],
            {
                "HVDEMO01": (80, 75, None),  # Thiếu CK
                "HVDEMO02": (85, 80, 85),    # Đủ điểm
                "HVDEMO03": (70, None, None),# Thiếu GK, CK
                "HVDEMO04": (90, 85, 90),    # Đủ điểm
                "HVDEMO08": (75, 70, 75),    # Đủ điểm
                "HVDEMO09": (None, None, None),
            },
            lock_at=None,
        )

        # Kỳ hiện tại 2026-2027 HK1 cho khóa K2026 (môn IT101 & EN101)
        ensure_lhp(
            "LHP-26HK1-IT101-K26",
            "IT101",
            (2026, 1),
            "GVDEMO01",
            "K2026",
            ["K26-KTPM", "K26-HTTT"],
            ["HVDEMO11", "HVDEMO12", "HVDEMO13", "HVDEMO14", "HVDEMO15", "HVDEMO16"],
            {
                "HVDEMO11": (80, 85, 80),
                "HVDEMO12": (90, 85, None),
                "HVDEMO13": (60, 65, 70),
                "HVDEMO14": (75, 70, None),
            },
            lock_at=None,
        )

        ensure_lhp(
            "LHP-26HK1-EN101-K26",
            "EN101",
            (2026, 1),
            "GVDEMO04",
            "K2026",
            ["K26-NNA"],
            ["HVDEMO17", "HVDEMO18", "HVDEMO19", "HVDEMO20"],
            {
                "HVDEMO17": (85, 80, 90),
                "HVDEMO18": (75, 75, None),
            },
            lock_at=None,
        )

        # Kỳ sắp tới 2026-2027 HK2: mở lớp IT102 cho K26-HTTT và ghi danh học lại HVDEMO05 (K2025)
        if course_repository.get_by_code(conn, "LHP-26HK2-IT102-DEMO") is None:
            ensure_lhp(
                "LHP-26HK2-IT102-DEMO",
                "IT102",
                (2026, 2),
                "GVDEMO02",
                "K2026",
                ["K26-HTTT"],
                ["HVDEMO14", "HVDEMO15", "HVDEMO16"],
                {},
                lock_at=None,
            )
            retake_lhp = course_repository.get_by_code(conn, "LHP-26HK2-IT102-DEMO")
            if retake_lhp is not None:
                enrollment_repository.create_enrollment(
                    conn,
                    lop_hoc_phan_id=int(retake_lhp["id"]),
                    mon_hoc_id=mon_ids["IT102"],
                    hoc_ky_id=hk_ids[(2026, 2)],
                    sinh_vien_id=sv_ids["HVDEMO05"],
                    nguon_ghi_danh="RETAKE",
                    now_iso=now_iso,
                )

        # Yêu cầu sửa điểm mẫu (1 chờ duyệt, 1 đã từ chối) nếu hệ thống chưa có yêu cầu nào
        existing_req_cnt = conn.execute("SELECT COUNT(*) FROM yeu_cau_sua_diem").fetchone()[0]
        admin_acc = account_repository.get_admin(conn)
        if existing_req_cnt == 0 and admin_acc is not None:
            kq_pending = conn.execute(
                """
                SELECT kq.id FROM ket_qua_hoc_tap kq
                JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
                JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
                WHERE lhp.ma_lhp = 'LHP-25HK1-IT101' AND sv.ma_sv = 'HVDEMO03'
                """
            ).fetchone()
            if kq_pending is not None:
                grade_request_repository.create_request(
                    conn,
                    ket_qua_id=int(kq_pending["id"]),
                    giang_vien_id=gv_ids["GVDEMO01"],
                    new_diem_cc_10=None,
                    new_diem_gk_10=75,
                    new_diem_ck_10=None,
                    ly_do="Cộng điểm bài tập bổ sung giữa kỳ (dữ liệu mẫu chờ duyệt).",
                    now_iso=now_iso,
                )

            kq_rejected = conn.execute(
                """
                SELECT kq.id FROM ket_qua_hoc_tap kq
                JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
                JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
                WHERE lhp.ma_lhp = 'LHP-25HK2-IT102' AND sv.ma_sv = 'HVDEMO07'
                """
            ).fetchone()
            if kq_rejected is not None:
                rej_id = grade_request_repository.create_request(
                    conn,
                    ket_qua_id=int(kq_rejected["id"]),
                    giang_vien_id=gv_ids["GVDEMO02"],
                    new_diem_cc_10=None,
                    new_diem_gk_10=None,
                    new_diem_ck_10=70,
                    ly_do="Đề nghị kiểm tra lại điểm thi cuối kỳ (dữ liệu mẫu đã xử lý).",
                    now_iso=now_iso,
                )
                grade_request_repository.resolve_request(
                    conn,
                    rej_id,
                    trang_thai="TU_CHOI",
                    admin_duyet_id=int(admin_acc["id"]),
                    ghi_chu_duyet="Phiếu chấm đối chiếu đúng với điểm đã công bố (mẫu).",
                    ngay_duyet=now_iso,
                )

        if any(summary.values()):
            audit_service.record_event(
                conn,
                sys_actor,
                action="SEED_DEMO",
                target_type="HE_THONG",
                target_id=None,
                target_code="DEMO",
                detail="Khởi tạo dữ liệu giả lập mẫu.",
            )

    return summary
