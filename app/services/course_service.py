from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.repositories import (
    catalog_repository,
    course_repository,
    enrollment_repository,
    profile_repository,
)
from app.security import Actor
from app.services import audit_service
from app.time_utils import local_today_iso, parse_utc_iso, utc_now, utc_now_iso
from app.validators import validate_code


def _require_admin(actor: Actor) -> None:
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được thực hiện thao tác này.")


def list_courses(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    hoc_ky_id: int | None = None,
    mon_hoc_id: int | None = None,
    giang_vien_id: int | None = None,
    trang_thai_diem: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    """Danh sách lớp học phần cho Admin (toàn viện) hoặc Giảng viên (chỉ lớp mình phụ trách)."""
    if actor.role == "ADMIN":
        scoped_gv_id = giang_vien_id
    elif actor.role == "LECTURER":
        if actor.giang_vien_id is None:
            raise AuthorizationError("Tài khoản giảng viên chưa liên kết hồ sơ.")
        scoped_gv_id = actor.giang_vien_id
    else:
        raise AuthorizationError("Bạn không có quyền xem danh sách lớp học phần này.")

    page = max(1, page)
    items, total = course_repository.list_lop_hoc_phan(
        conn,
        hoc_ky_id=hoc_ky_id,
        mon_hoc_id=mon_hoc_id,
        giang_vien_id=scoped_gv_id,
        trang_thai_diem=trang_thai_diem,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def list_student_courses(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    hoc_ky_id: int | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    """Danh sách lớp học phần của chính học viên đang đăng nhập (FR-22)."""
    if actor.role != "STUDENT" or actor.sinh_vien_id is None:
        raise AuthorizationError("Chỉ học viên mới xem được danh sách lớp của mình.")

    page = max(1, page)
    items, total = course_repository.list_student_courses(
        conn,
        actor.sinh_vien_id,
        hoc_ky_id=hoc_ky_id,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def get_course_detail(
    conn: sqlite3.Connection,
    actor: Actor,
    lhp_id: int,
    *,
    lop_cn_id_filter: int | None = None,
) -> dict[str, Any]:
    """Chi tiết LHP và danh sách ghi danh (kiểm tra quyền sở hữu đối tượng cho Giảng viên)."""
    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")

    if actor.role == "ADMIN":
        pass
    elif actor.role == "LECTURER":
        if actor.giang_vien_id is None or int(lhp["giang_vien_id"]) != int(actor.giang_vien_id):
            raise AuthorizationError("Bạn chỉ được xem lớp học phần do mình phụ trách.")
    else:
        raise AuthorizationError("Bạn không có quyền truy cập trang lớp học phần này.")

    classes = course_repository.list_participating_classes(conn, lhp_id)
    roster = enrollment_repository.list_by_lhp(conn, lhp_id, lop_cn_id=lop_cn_id_filter)
    can_delete_lhp = (
        actor.role == "ADMIN"
        and lhp["trang_thai_diem"] == "CHUA_KHOA"
        and course_repository.count_graded_or_requested_in_lhp(conn, lhp_id) == 0
    )
    is_past_deadline = utc_now() >= parse_utc_iso(lhp["han_khoa_diem"])
    return {
        "lhp": lhp,
        "classes": classes,
        "roster": roster,
        "can_delete_lhp": can_delete_lhp,
        "is_past_deadline": is_past_deadline,
    }


def create_course(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_lhp: str | None,
    mon_hoc_id: int,
    hoc_ky_id: int,
    giang_vien_id: int,
    lop_cn_ids: list[int],
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> dict[str, Any]:
    """
    Tạo lớp học phần và tự động ghi danh toàn bộ học viên đang học của các lớp tham gia (FR-16, FR-17).
    Thực hiện nguyên tử trong 1 giao dịch; nếu có bất kỳ xung đột nào sẽ rollback toàn bộ.
    """
    _require_admin(actor)
    code = validate_code(ma_lhp, "Mã lớp học phần")

    unique_lop_ids = list(dict.fromkeys(int(x) for x in lop_cn_ids))
    if not unique_lop_ids:
        raise ValidationError("Phải chọn ít nhất một lớp chuyên ngành tham gia lớp học phần.")

    if course_repository.get_by_code(conn, code) is not None:
        raise ConflictError(f"Mã lớp học phần '{code}' đã tồn tại.")

    mon_hoc = catalog_repository.get_mon_hoc_by_id(conn, mon_hoc_id)
    if not mon_hoc:
        raise NotFoundError("Môn học không tồn tại.")

    hoc_ky = catalog_repository.get_hoc_ky_by_id(conn, hoc_ky_id)
    if not hoc_ky:
        raise NotFoundError("Học kỳ không tồn tại.")

    gv = profile_repository.get_giang_vien_by_id(conn, giang_vien_id)
    if not gv:
        raise NotFoundError("Giảng viên phụ trách không tồn tại.")

    # A-06: không tạo LHP cho học kỳ quá khứ và không tạo khi đã quá hạn khóa
    if local_today_iso(tz_name) > hoc_ky["ngay_ket_thuc"]:
        raise ConflictError(
            f"Học kỳ {hoc_ky['ten_hoc_ky']} ({hoc_ky['nam_hoc']}) đã kết thúc ({hoc_ky['ngay_ket_thuc']}), "
            "không thể mở lớp học phần cho kỳ quá khứ (A-06)."
        )
    if utc_now() >= parse_utc_iso(hoc_ky["han_khoa_diem"]):
        raise ConflictError("Học kỳ đã đến hoặc qua hạn khóa điểm, không thể mở lớp học phần.")

    lop_objs: list[dict[str, Any]] = []
    for lid in unique_lop_ids:
        lop = catalog_repository.get_lop_cn_by_id(conn, lid)
        if not lop:
            raise NotFoundError(f"Không tìm thấy lớp chuyên ngành (ID={lid}).")
        lop_objs.append(lop)

    cohort_ids = {int(l["khoa_ts_id"]) for l in lop_objs}
    if len(cohort_ids) != 1:
        raise ValidationError(
            "Tất cả lớp chuyên ngành ghép chung một lớp học phần phải thuộc cùng một khóa tuyển sinh (BRL-07, D31)."
        )
    khoa_ts_id = next(iter(cohort_ids))

    now_iso = utc_now_iso()
    with transaction(conn, immediate=True):
        # Đọc lại tín chỉ danh mục trong giao dịch để snapshot (BRL-09)
        fresh_mon = catalog_repository.get_mon_hoc_by_id(conn, mon_hoc_id)
        assert fresh_mon is not None
        credits_snapshot = int(fresh_mon["so_tin_chi"])

        students = enrollment_repository.list_active_students_in_classes(conn, unique_lop_ids)
        conflicts: list[str] = []
        for sv in students:
            dup = enrollment_repository.get_by_student_subject_semester(
                conn, int(sv["id"]), mon_hoc_id, hoc_ky_id
            )
            if dup is not None:
                conflicts.append(
                    f"{sv['ma_sv']} ({sv['ho_ten']}) đã ghi danh môn này tại {dup['ma_lhp']}"
                )
                continue
            official = enrollment_repository.get_latest_official_result_for_subject(
                conn, int(sv["id"]), mon_hoc_id
            )
            if official is not None and int(official["dat"]) == 1:
                conflicts.append(
                    f"{sv['ma_sv']} ({sv['ho_ten']}) đã đạt môn này ở {official['ten_hoc_ky']} {official['nam_hoc']} (không hỗ trợ học cải thiện)"
                )

        if conflicts:
            sample = "; ".join(conflicts[:5])
            more = f" (và {len(conflicts) - 5} học viên khác)" if len(conflicts) > 5 else ""
            raise ConflictError(
                f"Không thể tạo lớp học phần do phát hiện xung đột ghi danh: {sample}{more}."
            )

        lhp_id = course_repository.create_lop_hoc_phan(
            conn,
            ma_lhp=code,
            mon_hoc_id=mon_hoc_id,
            hoc_ky_id=hoc_ky_id,
            giang_vien_id=giang_vien_id,
            khoa_ts_id=khoa_ts_id,
            so_tin_chi_snapshot=credits_snapshot,
            now_iso=now_iso,
        )
        for lid in unique_lop_ids:
            course_repository.attach_lop_cn(conn, lhp_id, lid)

        for sv in students:
            enrollment_repository.create_enrollment(
                conn,
                lop_hoc_phan_id=lhp_id,
                mon_hoc_id=mon_hoc_id,
                hoc_ky_id=hoc_ky_id,
                sinh_vien_id=int(sv["id"]),
                nguon_ghi_danh="AUTO",
                now_iso=now_iso,
            )

        lop_codes = ", ".join(l["ma_lop"] for l in lop_objs)
        audit_service.record_event(
            conn,
            actor,
            action="TAO_LOP_HOC_PHAN",
            target_type="LOP_HOC_PHAN",
            target_id=lhp_id,
            target_code=code,
            detail=(
                f"Mở lớp học phần {code} (môn {fresh_mon['ma_mon']}, {hoc_ky['ten_hoc_ky']} {hoc_ky['nam_hoc']}, "
                f"GV {gv['ma_gv']}, lớp {lop_codes}, ghi danh tự động {len(students)} HV)."
            ),
        )

    return {
        "lhp_id": lhp_id,
        "ma_lhp": code,
        "enrolled_count": len(students),
    }


def delete_course(conn: sqlite3.Connection, actor: Actor, lhp_id: int) -> None:
    """Xóa lớp học phần khi chưa khóa điểm và chưa có bất kỳ điểm thành phần nào (FR-18, BRL-08)."""
    _require_admin(actor)
    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")

    if lhp["trang_thai_diem"] == "DA_KHOA":
        raise ConflictError("Không thể xóa lớp học phần đã khóa điểm (BRL-18).")

    if course_repository.count_graded_or_requested_in_lhp(conn, lhp_id) > 0:
        raise ConflictError(
            "Lớp học phần đã có điểm (kể cả điểm 0) hoặc lịch sử điểm nên không thể xóa."
        )

    with transaction(conn, immediate=True):
        audit_service.record_event(
            conn,
            actor,
            action="XOA_LOP_HOC_PHAN",
            target_type="LOP_HOC_PHAN",
            target_id=lhp_id,
            target_code=lhp["ma_lhp"],
            detail=f"Xóa lớp học phần {lhp['ma_lhp']} cùng danh sách ghi danh chưa có điểm.",
        )
        course_repository.delete_lop_hoc_phan(conn, lhp_id)
