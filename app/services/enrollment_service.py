from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.repositories import course_repository, enrollment_repository, profile_repository
from app.security import Actor
from app.services import audit_service
from app.time_utils import parse_utc_iso, utc_now, utc_now_iso
from app.validators import validate_code


def _require_admin(actor: Actor) -> None:
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được quản lý ghi danh.")


def diagnose_retake_eligibility(
    conn: sqlite3.Connection,
    lhp: dict[str, Any],
    sv_detail: dict[str, Any],
) -> tuple[bool, str | None, dict[str, Any] | None]:
    """
    Kiểm tra toàn bộ điều kiện ghi danh học lại (BRL-11, D06, D07, D28, D31):
    - Học viên đang học
    - Thuộc khóa tuyển sinh trước khóa của LHP (nam_nhap_hoc < lhp.nam_nhap_hoc)
    - Chưa ghi danh cùng môn trong cùng học kỳ
    - Có kết quả chính thức gần nhất của môn này đã đủ điểm, ĐÃ KHÓA và KHÔNG ĐẠT (dat == 0)
    """
    if sv_detail["trang_thai"] != "DANG_HOC":
        return False, "Học viên không ở trạng thái Đang học.", None

    if int(sv_detail["nam_nhap_hoc"]) >= int(lhp["nam_nhap_hoc"]):
        return (
            False,
            f"Học viên thuộc khóa {sv_detail['ma_khoa_ts']} ({sv_detail['nam_nhap_hoc']}), "
            f"không phải khóa trước của LHP ({lhp['ma_khoa_ts']} - {lhp['nam_nhap_hoc']}).",
            None,
        )

    dup = enrollment_repository.get_by_student_subject_semester(
        conn, int(sv_detail["id"]), int(lhp["mon_hoc_id"]), int(lhp["hoc_ky_id"])
    )
    if dup is not None:
        return (
            False,
            f"Học viên đã ghi danh môn {lhp['ma_mon']} trong học kỳ này tại {dup['ma_lhp']}.",
            None,
        )

    official = enrollment_repository.get_latest_official_result_for_subject(
        conn, int(sv_detail["id"]), int(lhp["mon_hoc_id"])
    )
    if official is None:
        return (
            False,
            f"Học viên chưa có kết quả chính thức đủ điểm của môn {lhp['ma_mon']} (điểm thiếu chưa phải kết quả trượt).",
            None,
        )

    if official["trang_thai_diem"] != "DA_KHOA":
        return (
            False,
            f"Kết quả môn {lhp['ma_mon']} ở {official['ma_lhp']} chưa được khóa điểm.",
            official,
        )

    if int(official["dat"]) == 1:
        return (
            False,
            f"Học viên đã đạt môn {lhp['ma_mon']} (ĐTK {(int(official['diem_tk_100']) / 100):.2f}), không hỗ trợ học cải thiện (D07).",
            official,
        )

    return True, None, official


def get_retake_candidates_page(
    conn: sqlite3.Connection,
    actor: Actor,
    lhp_id: int,
    *,
    search: str | None = None,
) -> dict[str, Any]:
    _require_admin(actor)
    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")

    is_locked = lhp["trang_thai_diem"] == "DA_KHOA"
    is_past_deadline = utc_now() >= parse_utc_iso(lhp["han_khoa_diem"])

    clean_search = (search or "").strip()
    candidates = enrollment_repository.list_eligible_retake_candidates(
        conn,
        mon_hoc_id=int(lhp["mon_hoc_id"]),
        hoc_ky_id=int(lhp["hoc_ky_id"]),
        target_nam_nhap_hoc=int(lhp["nam_nhap_hoc"]),
        search=clean_search or None,
    )

    diagnosis_message: str | None = None
    if clean_search and not candidates:
        sv_exact = profile_repository.get_sinh_vien_by_code(conn, clean_search)
        if sv_exact:
            sv_detail = profile_repository.get_sinh_vien_detail(conn, int(sv_exact["id"]))
            if sv_detail:
                ok, reason, _ = diagnose_retake_eligibility(conn, lhp, sv_detail)
                if not ok and reason:
                    diagnosis_message = f"{sv_detail['ma_sv']} ({sv_detail['ho_ten']}): {reason}"

    return {
        "lhp": lhp,
        "candidates": candidates,
        "search": clean_search,
        "diagnosis_message": diagnosis_message,
        "can_enroll": (not is_locked) and (not is_past_deadline),
        "is_locked": is_locked,
        "is_past_deadline": is_past_deadline,
    }


def enroll_retake(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    lhp_id: int,
    ma_sv: str | None,
) -> int:
    """Ghi danh học lại thủ công (FR-19, BRL-11)."""
    _require_admin(actor)
    code = validate_code(ma_sv, "Mã học viên")

    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")
    if lhp["trang_thai_diem"] == "DA_KHOA":
        raise ConflictError("Lớp học phần đã khóa điểm, không thể ghi danh học lại.")
    if utc_now() >= parse_utc_iso(lhp["han_khoa_diem"]):
        raise ConflictError("Lớp học phần đã quá hạn khóa điểm, không thể ghi danh học lại.")

    sv = profile_repository.get_sinh_vien_by_code(conn, code)
    if not sv:
        raise NotFoundError(f"Không tìm thấy học viên có mã '{code}'.")
    sv_detail = profile_repository.get_sinh_vien_detail(conn, int(sv["id"]))
    assert sv_detail is not None

    now_iso = utc_now_iso()
    with transaction(conn, immediate=True):
        # Đọc lại LHP trong transaction chống race condition
        fresh_lhp = course_repository.get_by_id(conn, lhp_id)
        assert fresh_lhp is not None
        if fresh_lhp["trang_thai_diem"] == "DA_KHOA" or utc_now() >= parse_utc_iso(fresh_lhp["han_khoa_diem"]):
            raise ConflictError("Lớp học phần đã khóa hoặc quá hạn, không thể ghi danh.")

        ok, reason, _ = diagnose_retake_eligibility(conn, fresh_lhp, sv_detail)
        if not ok:
            raise ConflictError(reason or "Học viên không đủ điều kiện học lại.")

        kq_id = enrollment_repository.create_enrollment(
            conn,
            lop_hoc_phan_id=lhp_id,
            mon_hoc_id=int(fresh_lhp["mon_hoc_id"]),
            hoc_ky_id=int(fresh_lhp["hoc_ky_id"]),
            sinh_vien_id=int(sv_detail["id"]),
            nguon_ghi_danh="RETAKE",
            now_iso=now_iso,
        )
        audit_service.record_event(
            conn,
            actor,
            action="GHI_DANH_HOC_LAI",
            target_type="KET_QUA_HOC_TAP",
            target_id=kq_id,
            target_code=f"{fresh_lhp['ma_lhp']}:{sv_detail['ma_sv']}",
            detail=f"Ghi danh học lại {sv_detail['ma_sv']} ({sv_detail['ho_ten']}) vào lớp học phần {fresh_lhp['ma_lhp']}.",
        )
    return kq_id


def delete_enrollment(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    lhp_id: int,
    ket_qua_id: int,
) -> None:
    """Xóa một bản ghi ghi danh khi LHP chưa khóa và chưa có bất kỳ điểm nào kể cả 0 (FR-20, BRL-13)."""
    _require_admin(actor)
    kq = enrollment_repository.get_by_id(conn, ket_qua_id)
    if not kq or int(kq["lop_hoc_phan_id"]) != lhp_id:
        raise NotFoundError("Không tìm thấy bản ghi ghi danh trong lớp học phần này.")

    if kq["trang_thai_diem"] == "DA_KHOA":
        raise ConflictError("Lớp học phần đã khóa điểm, không thể xóa ghi danh (D29).")

    if (
        kq["diem_cc_10"] is not None
        or kq["diem_gk_10"] is not None
        or kq["diem_ck_10"] is not None
    ):
        raise ConflictError("Ghi danh đã phát sinh điểm thành phần (kể cả điểm 0), không thể xóa (BRL-13).")

    if enrollment_repository.count_grade_history_or_requests(conn, ket_qua_id) > 0:
        raise ConflictError("Ghi danh đã có lịch sử điểm hoặc yêu cầu sửa điểm, không thể xóa.")

    with transaction(conn, immediate=True):
        audit_service.record_event(
            conn,
            actor,
            action="XOA_GHI_DANH",
            target_type="KET_QUA_HOC_TAP",
            target_id=ket_qua_id,
            target_code=f"{kq['ma_lhp']}:{kq['ma_sv']}",
            detail=f"Xóa ghi danh học viên {kq['ma_sv']} khỏi lớp học phần {kq['ma_lhp']}.",
        )
        enrollment_repository.delete_enrollment(conn, ket_qua_id)
