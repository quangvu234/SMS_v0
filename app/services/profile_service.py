from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.repositories import account_repository, catalog_repository, profile_repository
from app.security import Actor, hash_password
from app.services import audit_service
from app.time_utils import local_today_iso, utc_now_iso
from app.validators import (
    validate_birth_date,
    validate_code,
    validate_name,
    validate_optional_email,
    validate_optional_phone,
    validate_optional_text,
)

STUDENT_STATUS_LABELS = {
    "DANG_HOC": "Đang học",
    "DA_TOT_NGHIEP": "Đã tốt nghiệp",
    "THOI_HOC": "Thôi học",
}

VALID_GENDERS = ("Nam", "Nữ", "Khác")


def _require_admin(actor: Actor) -> None:
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được quản lý hồ sơ.")


def _validate_student_intake_for_class(
    conn: sqlite3.Connection, lop_cn: dict[str, Any], tz_name: str
) -> None:
    """
    Kiểm tra BRL-03 / D24 / D26 và giả định A-06:
    - Phải thiết lập HK1 của năm nhập học của khóa tuyển sinh.
    - Ngày hiện tại phải trước ngày bắt đầu HK1 đó (đúng ngày bắt đầu bị từ chối).
    - Lớp chuyên ngành chưa mở lớp học phần trước đó.
    """
    nam_nhap_hoc = int(lop_cn["nam_nhap_hoc"])
    hk1 = catalog_repository.get_hoc_ky_by_year_term(conn, nam_nhap_hoc, 1)
    if hk1 is None:
        raise ConflictError(
            f"Chưa thiết lập Học kỳ 1 năm học {nam_nhap_hoc}-{nam_nhap_hoc + 1} cho khóa tuyển sinh {lop_cn['ma_khoa_ts']}."
        )
    today_iso = local_today_iso(tz_name)
    if today_iso >= hk1["ngay_bat_dau"]:
        raise ConflictError(
            f"Đã đến hoặc qua ngày bắt đầu HK1 ({hk1['ngay_bat_dau']}) của khóa {lop_cn['ma_khoa_ts']}. "
            "Không thể thêm học viên mới sau thời điểm bắt đầu năm học (BRL-03)."
        )
    if catalog_repository.count_lop_cn_lhp(conn, int(lop_cn["id"])) > 0:
        raise ConflictError(
            f"Lớp {lop_cn['ma_lop']} đã mở lớp học phần. Cần hoàn tất nhập danh sách học viên trước khi mở lớp học phần (A-06)."
        )


# ======================== HỌC VIÊN ========================
def list_students(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    khoa_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_ts_id: int | None = None,
    lop_cn_id: int | None = None,
    trang_thai: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    status_filter = trang_thai if trang_thai in STUDENT_STATUS_LABELS else None
    items, total = profile_repository.list_sinh_vien(
        conn,
        khoa_id=khoa_id,
        chuyen_nganh_id=chuyen_nganh_id,
        khoa_ts_id=khoa_ts_id,
        lop_cn_id=lop_cn_id,
        trang_thai=status_filter,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def get_student_detail(conn: sqlite3.Connection, actor: Actor, sinh_vien_id: int) -> dict[str, Any]:
    _require_admin(actor)
    sv = profile_repository.get_sinh_vien_detail(conn, sinh_vien_id)
    if not sv:
        raise NotFoundError("Không tìm thấy hồ sơ học viên.")
    return sv


def create_student(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_sv: str | None,
    ho_ten: str | None,
    ngay_sinh: str | None,
    gioi_tinh: str | None,
    email: str | None,
    sdt: str | None,
    que_quan: str | None,
    lop_cn_id: int,
    trang_thai: str | None = "DANG_HOC",
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> int:
    """Tạo hồ sơ học viên và tài khoản mặc định trong cùng một transaction (FR-11, D32)."""
    _require_admin(actor)
    code = validate_code(ma_sv, "Mã học viên")
    name = validate_name(ho_ten, "Họ tên học viên")
    dob = validate_birth_date(ngay_sinh)
    gender = (gioi_tinh or "").strip()
    if gender not in VALID_GENDERS:
        raise ValidationError("Giới tính phải là Nam, Nữ hoặc Khác.")

    clean_email = validate_optional_email(email)
    clean_sdt = validate_optional_phone(sdt)
    clean_que = validate_optional_text(que_quan, "Quê quán", 150)

    status = (trang_thai or "DANG_HOC").strip()
    if status not in STUDENT_STATUS_LABELS:
        raise ValidationError("Trạng thái học viên không hợp lệ.")

    lop_cn = catalog_repository.get_lop_cn_by_id(conn, lop_cn_id)
    if not lop_cn:
        raise NotFoundError("Lớp chuyên ngành không tồn tại.")

    _validate_student_intake_for_class(conn, lop_cn, tz_name)

    if profile_repository.get_sinh_vien_by_code(conn, code) is not None:
        raise ConflictError(f"Mã học viên '{code}' đã tồn tại.")
    if account_repository.get_by_username(conn, code) is not None:
        raise ConflictError(f"Mã '{code}' bị trùng với tên đăng nhập đã tồn tại trong hệ thống.")

    pw_hash = hash_password(code)
    now_iso = utc_now_iso()
    with transaction(conn):
        sv_id = profile_repository.create_sinh_vien(
            conn,
            ma_sv=code,
            ho_ten=name,
            ngay_sinh=dob,
            gioi_tinh=gender,
            email=clean_email,
            sdt=clean_sdt,
            que_quan=clean_que,
            lop_cn_id=lop_cn_id,
            trang_thai=status,
            now_iso=now_iso,
        )
        account_repository.create_account(
            conn,
            username=code,
            password_hash=pw_hash,
            role="STUDENT",
            sinh_vien_id=sv_id,
            giang_vien_id=None,
            is_active=1,
            must_change_password=1,
            now_iso=now_iso,
        )
        audit_service.record_event(
            conn,
            actor,
            action="TAO_HO_SO_HOC_VIEN",
            target_type="SINH_VIEN",
            target_id=sv_id,
            target_code=code,
            detail=f"Tạo hồ sơ học viên {code} - {name}, lớp {lop_cn['ma_lop']} và tài khoản mặc định.",
        )
    return sv_id


def update_student(
    conn: sqlite3.Connection,
    actor: Actor,
    sinh_vien_id: int,
    *,
    ho_ten: str | None,
    ngay_sinh: str | None,
    gioi_tinh: str | None,
    email: str | None,
    sdt: str | None,
    que_quan: str | None,
    lop_cn_id: int,
    trang_thai: str | None,
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> None:
    """Cập nhật hồ sơ và trạng thái học viên (FR-12, FR-13, D19, A-04/05, A-07)."""
    _require_admin(actor)
    existing = profile_repository.get_sinh_vien_detail(conn, sinh_vien_id)
    if not existing:
        raise NotFoundError("Không tìm thấy hồ sơ học viên.")

    name = validate_name(ho_ten, "Họ tên học viên")
    dob = validate_birth_date(ngay_sinh)
    gender = (gioi_tinh or "").strip()
    if gender not in VALID_GENDERS:
        raise ValidationError("Giới tính phải là Nam, Nữ hoặc Khác.")
    clean_email = validate_optional_email(email)
    clean_sdt = validate_optional_phone(sdt)
    clean_que = validate_optional_text(que_quan, "Quê quán", 150)

    new_status = (trang_thai or existing["trang_thai"]).strip()
    if new_status not in STUDENT_STATUS_LABELS:
        raise ValidationError("Trạng thái học viên không hợp lệ.")

    # A-07: không tự hoàn nguyên trạng thái tốt nghiệp / thôi học về đang học
    if existing["trang_thai"] in ("DA_TOT_NGHIEP", "THOI_HOC") and new_status == "DANG_HOC":
        raise ConflictError(
            "Không hỗ trợ hoàn nguyên trạng thái Đã tốt nghiệp hoặc Thôi học về Đang học (A-07)."
        )

    # D19 & A-04/05: chỉ sửa lớp nhập nhầm nếu chưa phát sinh ghi danh
    if int(lop_cn_id) != int(existing["lop_cn_id"]):
        if profile_repository.count_sinh_vien_enrollments(conn, sinh_vien_id) > 0:
            raise ConflictError("Không hỗ trợ chuyển lớp chuyên ngành sau khi học viên đã có dữ liệu ghi danh (D19).")
        target_lop = catalog_repository.get_lop_cn_by_id(conn, lop_cn_id)
        if not target_lop:
            raise NotFoundError("Lớp chuyên ngành đích không tồn tại.")
        _validate_student_intake_for_class(conn, target_lop, tz_name)

    now_iso = utc_now_iso()
    with transaction(conn):
        profile_repository.update_sinh_vien(
            conn,
            sinh_vien_id,
            ho_ten=name,
            ngay_sinh=dob,
            gioi_tinh=gender,
            email=clean_email,
            sdt=clean_sdt,
            que_quan=clean_que,
            lop_cn_id=int(lop_cn_id),
            trang_thai=new_status,
            now_iso=now_iso,
        )
        action = (
            "CAP_NHAT_TRANG_THAI_HOC_VIEN"
            if new_status != existing["trang_thai"]
            else "SUA_HO_SO_HOC_VIEN"
        )
        audit_service.record_event(
            conn,
            actor,
            action=action,
            target_type="SINH_VIEN",
            target_id=sinh_vien_id,
            target_code=existing["ma_sv"],
            detail=f"Cập nhật hồ sơ học viên {existing['ma_sv']} (trạng thái: {STUDENT_STATUS_LABELS[new_status]}).",
        )


def delete_student(conn: sqlite3.Connection, actor: Actor, sinh_vien_id: int) -> None:
    """
    Xóa hồ sơ học viên và tài khoản liên kết trong cùng transaction nếu chưa có dữ liệu học tập (BRL-05).
    Giữ lại nhật ký kiểm toán bằng snapshot.
    """
    _require_admin(actor)
    existing = profile_repository.get_sinh_vien_detail(conn, sinh_vien_id)
    if not existing:
        raise NotFoundError("Không tìm thấy hồ sơ học viên.")

    if profile_repository.count_sinh_vien_enrollments(conn, sinh_vien_id) > 0:
        raise ConflictError(
            "Học viên đã phát sinh dữ liệu ghi danh/học tập nên không thể xóa. "
            "Vui lòng vô hiệu hóa tài khoản nếu muốn chặn đăng nhập (D16)."
        )

    with transaction(conn):
        audit_service.record_event(
            conn,
            actor,
            action="XOA_HO_SO_HOC_VIEN",
            target_type="SINH_VIEN",
            target_id=sinh_vien_id,
            target_code=existing["ma_sv"],
            detail=f"Xóa hồ sơ học viên {existing['ma_sv']} - {existing['ho_ten']} và tài khoản liên kết.",
        )
        account_repository.delete_by_sinh_vien_id(conn, sinh_vien_id)
        profile_repository.delete_sinh_vien(conn, sinh_vien_id)


# ======================== GIẢNG VIÊN ========================
def list_lecturers(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    khoa_id: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    items, total = profile_repository.list_giang_vien(
        conn,
        khoa_id=khoa_id,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def get_lecturer_detail(conn: sqlite3.Connection, actor: Actor, giang_vien_id: int) -> dict[str, Any]:
    _require_admin(actor)
    gv = profile_repository.get_giang_vien_detail(conn, giang_vien_id)
    if not gv:
        raise NotFoundError("Không tìm thấy hồ sơ giảng viên.")
    return gv


def create_lecturer(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_gv: str | None,
    ho_ten: str | None,
    khoa_id: int,
    email: str | None,
    sdt: str | None,
    hoc_vi: str | None,
) -> int:
    """Tạo hồ sơ giảng viên và tài khoản mặc định trong cùng transaction (FR-14, D32)."""
    _require_admin(actor)
    code = validate_code(ma_gv, "Mã giảng viên")
    name = validate_name(ho_ten, "Họ tên giảng viên")
    if catalog_repository.get_khoa_by_id(conn, khoa_id) is None:
        raise NotFoundError("Khoa công tác không tồn tại.")

    clean_email = validate_optional_email(email)
    clean_sdt = validate_optional_phone(sdt)
    clean_hoc_vi = validate_optional_text(hoc_vi, "Học vị", 80)

    if profile_repository.get_giang_vien_by_code(conn, code) is not None:
        raise ConflictError(f"Mã giảng viên '{code}' đã tồn tại.")
    if account_repository.get_by_username(conn, code) is not None:
        raise ConflictError(f"Mã '{code}' bị trùng với tên đăng nhập đã tồn tại trong hệ thống.")

    pw_hash = hash_password(code)
    now_iso = utc_now_iso()
    with transaction(conn):
        gv_id = profile_repository.create_giang_vien(
            conn,
            ma_gv=code,
            ho_ten=name,
            khoa_id=khoa_id,
            email=clean_email,
            sdt=clean_sdt,
            hoc_vi=clean_hoc_vi,
            now_iso=now_iso,
        )
        account_repository.create_account(
            conn,
            username=code,
            password_hash=pw_hash,
            role="LECTURER",
            sinh_vien_id=None,
            giang_vien_id=gv_id,
            is_active=1,
            must_change_password=1,
            now_iso=now_iso,
        )
        audit_service.record_event(
            conn,
            actor,
            action="TAO_HO_SO_GIANG_VIEN",
            target_type="GIANG_VIEN",
            target_id=gv_id,
            target_code=code,
            detail=f"Tạo hồ sơ giảng viên {code} - {name} và tài khoản mặc định.",
        )
    return gv_id


def update_lecturer(
    conn: sqlite3.Connection,
    actor: Actor,
    giang_vien_id: int,
    *,
    ho_ten: str | None,
    khoa_id: int,
    email: str | None,
    sdt: str | None,
    hoc_vi: str | None,
) -> None:
    _require_admin(actor)
    existing = profile_repository.get_giang_vien_detail(conn, giang_vien_id)
    if not existing:
        raise NotFoundError("Không tìm thấy hồ sơ giảng viên.")

    name = validate_name(ho_ten, "Họ tên giảng viên")
    if catalog_repository.get_khoa_by_id(conn, khoa_id) is None:
        raise NotFoundError("Khoa công tác không tồn tại.")

    clean_email = validate_optional_email(email)
    clean_sdt = validate_optional_phone(sdt)
    clean_hoc_vi = validate_optional_text(hoc_vi, "Học vị", 80)

    now_iso = utc_now_iso()
    with transaction(conn):
        profile_repository.update_giang_vien(
            conn,
            giang_vien_id,
            ho_ten=name,
            khoa_id=khoa_id,
            email=clean_email,
            sdt=clean_sdt,
            hoc_vi=clean_hoc_vi,
            now_iso=now_iso,
        )
        audit_service.record_event(
            conn,
            actor,
            action="SUA_HO_SO_GIANG_VIEN",
            target_type="GIANG_VIEN",
            target_id=giang_vien_id,
            target_code=existing["ma_gv"],
            detail=f"Cập nhật hồ sơ giảng viên {existing['ma_gv']} - {name}.",
        )


def delete_lecturer(conn: sqlite3.Connection, actor: Actor, giang_vien_id: int) -> None:
    _require_admin(actor)
    existing = profile_repository.get_giang_vien_detail(conn, giang_vien_id)
    if not existing:
        raise NotFoundError("Không tìm thấy hồ sơ giảng viên.")

    if profile_repository.count_giang_vien_references(conn, giang_vien_id) > 0:
        raise ConflictError(
            "Giảng viên đã được phân công lớp học phần hoặc có yêu cầu sửa điểm, không thể xóa. "
            "Vui lòng vô hiệu hóa tài khoản nếu muốn chặn đăng nhập."
        )

    with transaction(conn):
        audit_service.record_event(
            conn,
            actor,
            action="XOA_HO_SO_GIANG_VIEN",
            target_type="GIANG_VIEN",
            target_id=giang_vien_id,
            target_code=existing["ma_gv"],
            detail=f"Xóa hồ sơ giảng viên {existing['ma_gv']} - {existing['ho_ten']} và tài khoản liên kết.",
        )
        account_repository.delete_by_giang_vien_id(conn, giang_vien_id)
        profile_repository.delete_giang_vien(conn, giang_vien_id)


# ======================== HỒ SƠ CÁ NHÂN (FR-15) ========================
def get_own_profile(conn: sqlite3.Connection, actor: Actor) -> dict[str, Any]:
    """Lấy hồ sơ chỉ đọc của chính người dùng đang đăng nhập (D39, FR-15)."""
    if actor.role == "STUDENT":
        if actor.sinh_vien_id is None:
            raise NotFoundError("Tài khoản chưa liên kết hồ sơ học viên.")
        sv = profile_repository.get_sinh_vien_detail(conn, actor.sinh_vien_id)
        if not sv:
            raise NotFoundError("Không tìm thấy hồ sơ học viên.")
        return {"kind": "STUDENT", "profile": sv}

    if actor.role == "LECTURER":
        if actor.giang_vien_id is None:
            raise NotFoundError("Tài khoản chưa liên kết hồ sơ giảng viên.")
        gv = profile_repository.get_giang_vien_detail(conn, actor.giang_vien_id)
        if not gv:
            raise NotFoundError("Không tìm thấy hồ sơ giảng viên.")
        return {"kind": "LECTURER", "profile": gv}

    return {
        "kind": "ADMIN",
        "profile": {
            "username": actor.username,
            "role_label": actor.role_label,
            "display_name": actor.display_name,
        },
    }
