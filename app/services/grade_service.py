from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.repositories import course_repository, enrollment_repository, grade_repository
from app.security import Actor, system_actor
from app.services import audit_service
from app.time_utils import parse_utc_iso, utc_now, utc_now_iso
from app.validators import parse_grade_10


def _lock_single_lhp_in_tx(
    conn: sqlite3.Connection,
    lhp: dict[str, Any],
    actor: Actor,
    *,
    nguon_khoa: str,
    now_iso: str,
) -> int:
    """
    Khóa 1 LHP trong transaction đã mở:
    - Chuyển các điểm thành phần NULL -> 0 (D12, BRL-17)
    - Ghi lich_su_sua_diem cho từng bản ghi có chuyển NULL -> 0
    - Cập nhật trang_thai_diem = 'DA_KHOA'
    - Ghi nhat_ky_he_thong
    """
    lhp_id = int(lhp["id"])
    updated_count = course_repository.mark_locked(
        conn, lhp_id, ngay_khoa=now_iso, nguon_khoa=nguon_khoa
    )
    if updated_count == 0:
        return 0

    nguon_ls = "KHOA_TU_DONG" if nguon_khoa == "TU_DONG" else "KHOA_THU_CONG"
    missing_rows = grade_repository.list_missing_grade_rows_in_lhp(conn, lhp_id)
    for row in missing_rows:
        old_cc = row["diem_cc_10"]
        old_gk = row["diem_gk_10"]
        old_ck = row["diem_ck_10"]
        new_cc = 0 if old_cc is None else old_cc
        new_gk = 0 if old_gk is None else old_gk
        new_ck = 0 if old_ck is None else old_ck
        grade_repository.update_scores(
            conn,
            int(row["id"]),
            diem_cc_10=new_cc,
            diem_gk_10=new_gk,
            diem_ck_10=new_ck,
            now_iso=now_iso,
        )
        grade_repository.insert_grade_history(
            conn,
            ket_qua_id=int(row["id"]),
            yeu_cau_id=None,
            actor_account_id=actor.account_id,
            actor_username_snapshot=actor.username,
            actor_kind=actor.kind,
            old_diem_cc_10=old_cc,
            old_diem_gk_10=old_gk,
            old_diem_ck_10=old_ck,
            new_diem_cc_10=new_cc,
            new_diem_gk_10=new_gk,
            new_diem_ck_10=new_ck,
            nguon_thay_doi=nguon_ls,
            ghi_chu="Tự gán 0 cho điểm thành phần còn thiếu khi khóa điểm.",
            created_at=now_iso,
        )

    audit_service.record_event(
        conn,
        actor,
        action="KHOA_DIEM_TU_DONG" if nguon_khoa == "TU_DONG" else "KHOA_DIEM_THU_CONG",
        target_type="LOP_HOC_PHAN",
        target_id=lhp_id,
        target_code=lhp["ma_lhp"],
        detail=f"Khóa bảng điểm LHP {lhp['ma_lhp']} ({nguon_khoa}), tự gán 0 cho {len(missing_rows)} kết quả thiếu điểm.",
    )
    return len(missing_rows)


def lock_course(
    conn: sqlite3.Connection,
    actor: Actor,
    lhp_id: int,
) -> dict[str, int]:
    """Khóa điểm thủ công trước hạn bởi Admin (FR-25, BRL-17)."""
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được khóa điểm thủ công.")

    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")

    if lhp["trang_thai_diem"] == "DA_KHOA":
        raise ConflictError("Lớp học phần này đã được khóa điểm trước đó (không thể khóa lại).")

    now_iso = utc_now_iso()
    with transaction(conn, immediate=True):
        fresh = course_repository.get_by_id(conn, lhp_id)
        assert fresh is not None
        if fresh["trang_thai_diem"] == "DA_KHOA":
            raise ConflictError("Lớp học phần đã được khóa điểm trước đó.")
        zeroed = _lock_single_lhp_in_tx(
            conn, fresh, actor, nguon_khoa="THU_CONG", now_iso=now_iso
        )
    return {"zeroed_records": zeroed}


def lock_due_courses(conn: sqlite3.Connection) -> dict[str, int]:
    """
    Khóa tất cả LHP chưa khóa đã đến hạn (FR-26, NFR-11: an toàn khi chạy lại nhiều lần).
    """
    now_iso = utc_now_iso()
    actor = system_actor()
    due_list = course_repository.list_due_unlocked_lhp(conn, now_iso)
    locked_courses = 0
    zeroed_records = 0

    for lhp in due_list:
        with transaction(conn, immediate=True):
            fresh = course_repository.get_by_id(conn, int(lhp["id"]))
            if not fresh or fresh["trang_thai_diem"] != "CHUA_KHOA":
                continue
            affected = _lock_single_lhp_in_tx(
                conn, fresh, actor, nguon_khoa="TU_DONG", now_iso=now_iso
            )
            locked_courses += 1
            zeroed_records += affected

    return {"locked_courses": locked_courses, "zeroed_records": zeroed_records}


def save_course_grades(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    lhp_id: int,
    entries: dict[int, dict[str, str | None]],
) -> dict[str, int]:
    """
    Giảng viên phụ trách nhập/sửa điểm thành phần (FR-23, FR-24, BRL-14, BRL-15).
    Validation toàn bộ bảng trước khi mở giao dịch cập nhật; không cập nhật một phần khi có lỗi.
    """
    if actor.role != "LECTURER" or actor.giang_vien_id is None:
        raise AuthorizationError("Chỉ Giảng viên phụ trách mới được nhập điểm trực tiếp (BRL-14).")
    if not actor.is_active or actor.must_change_password:
        raise AuthorizationError("Tài khoản không đủ điều kiện thao tác nhập điểm.")

    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")
    if int(lhp["giang_vien_id"]) != int(actor.giang_vien_id):
        raise AuthorizationError("Bạn chỉ được nhập điểm cho lớp học phần mình phụ trách.")
    if lhp["trang_thai_diem"] == "DA_KHOA":
        raise ConflictError("Bảng điểm đã khóa vĩnh viễn. Vui lòng gửi yêu cầu sửa điểm nếu cần điều chỉnh.")
    if utc_now() >= parse_utc_iso(lhp["han_khoa_diem"]):
        raise ConflictError("Đã đến hoặc quá hạn khóa điểm, không thể nhập điểm trực tiếp (A-01).")

    roster = enrollment_repository.list_by_lhp(conn, lhp_id)
    roster_map = {int(r["id"]): r for r in roster}

    parsed_changes: list[tuple[dict[str, Any], int | None, int | None, int | None]] = []
    for kq_id, raw_fields in entries.items():
        if kq_id not in roster_map:
            raise AuthorizationError("Phát hiện mã kết quả học tập không thuộc lớp học phần này.")
        row = roster_map[kq_id]

        def resolve_field(field_key: str, db_col: str, label: str) -> int | None:
            if field_key not in raw_fields or raw_fields[field_key] is None:
                return row[db_col]
            raw_val = raw_fields[field_key]
            assert raw_val is not None
            trimmed = raw_val.strip()
            if trimmed == "":
                if row[db_col] is not None:
                    raise ValidationError(
                        f"Học viên {row['ma_sv']}: không được xóa {label} đã nhập về trống (A-07)."
                    )
                return None
            return parse_grade_10(trimmed, f"{label} ({row['ma_sv']})")

        new_cc = resolve_field("cc", "diem_cc_10", "Điểm CC")
        new_gk = resolve_field("gk", "diem_gk_10", "Điểm GK")
        new_ck = resolve_field("ck", "diem_ck_10", "Điểm CK")

        if (
            new_cc != row["diem_cc_10"]
            or new_gk != row["diem_gk_10"]
            or new_ck != row["diem_ck_10"]
        ):
            parsed_changes.append((row, new_cc, new_gk, new_ck))

    if not parsed_changes:
        return {"updated_count": 0}

    now_iso = utc_now_iso()
    with transaction(conn, immediate=True):
        fresh_lhp = course_repository.get_by_id(conn, lhp_id)
        assert fresh_lhp is not None
        if fresh_lhp["trang_thai_diem"] == "DA_KHOA" or utc_now() >= parse_utc_iso(
            fresh_lhp["han_khoa_diem"]
        ):
            raise ConflictError("Lớp học phần đã khóa hoặc quá hạn trong lúc lưu điểm.")

        for row, new_cc, new_gk, new_ck in parsed_changes:
            kq_id = int(row["id"])
            grade_repository.update_scores(
                conn,
                kq_id,
                diem_cc_10=new_cc,
                diem_gk_10=new_gk,
                diem_ck_10=new_ck,
                now_iso=now_iso,
            )
            grade_repository.insert_grade_history(
                conn,
                ket_qua_id=kq_id,
                yeu_cau_id=None,
                actor_account_id=actor.account_id,
                actor_username_snapshot=actor.username,
                actor_kind="USER",
                old_diem_cc_10=row["diem_cc_10"],
                old_diem_gk_10=row["diem_gk_10"],
                old_diem_ck_10=row["diem_ck_10"],
                new_diem_cc_10=new_cc,
                new_diem_gk_10=new_gk,
                new_diem_ck_10=new_ck,
                nguon_thay_doi="NHAP_DIEM",
                ghi_chu=f"Giảng viên nhập/cập nhật điểm LHP {fresh_lhp['ma_lhp']}.",
                created_at=now_iso,
            )

    return {"updated_count": len(parsed_changes)}


def list_grade_history(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    nguon_thay_doi: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 25,
) -> dict[str, Any]:
    """Xem lịch sử thay đổi điểm (chỉ Admin, FR-31)."""
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được xem lịch sử thay đổi điểm.")

    page = max(1, page)
    valid_sources = ("NHAP_DIEM", "KHOA_THU_CONG", "KHOA_TU_DONG", "DUYET_YEU_CAU")
    src = nguon_thay_doi if nguon_thay_doi in valid_sources else None
    items, total = grade_repository.list_grade_history(
        conn,
        nguon_thay_doi=src,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}
