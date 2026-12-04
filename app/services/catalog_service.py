from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.repositories import catalog_repository
from app.security import Actor
from app.services import audit_service
from app.time_utils import local_datetime_to_utc_iso, parse_utc_iso, utc_now, utc_now_iso
from app.validators import validate_code, validate_iso_date, validate_name


def _require_admin(actor: Actor) -> None:
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được thao tác danh mục.")


def _paginate_meta(total: int, page: int, per_page: int) -> tuple[int, int]:
    page = max(1, page)
    total_pages = max(1, (total + per_page - 1) // per_page)
    return page, total_pages


# ======================== KHOA ========================
def list_khoa(
    conn: sqlite3.Connection, actor: Actor, *, search: str | None = None, page: int = 1, per_page: int = 20
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    items, total = catalog_repository.list_khoa(
        conn, search=(search or "").strip() or None, limit=per_page, offset=(page - 1) * per_page
    )
    page, total_pages = _paginate_meta(total, page, per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def create_khoa(conn: sqlite3.Connection, actor: Actor, *, ma_khoa: str | None, ten_khoa: str | None) -> int:
    _require_admin(actor)
    code = validate_code(ma_khoa, "Mã khoa")
    name = validate_name(ten_khoa, "Tên khoa")
    if catalog_repository.get_khoa_by_code(conn, code) is not None:
        raise ConflictError(f"Mã khoa '{code}' đã tồn tại.")

    now_iso = utc_now_iso()
    with transaction(conn):
        new_id = catalog_repository.create_khoa(conn, code, name, now_iso)
        audit_service.record_event(
            conn,
            actor,
            action="TAO_KHOA",
            target_type="KHOA",
            target_id=new_id,
            target_code=code,
            detail=f"Tạo khoa {code} - {name}.",
        )
    return new_id


def update_khoa(
    conn: sqlite3.Connection, actor: Actor, khoa_id: int, *, ma_khoa: str | None, ten_khoa: str | None
) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_khoa_by_id(conn, khoa_id)
    if not existing:
        raise NotFoundError("Không tìm thấy khoa.")
    code = validate_code(ma_khoa, "Mã khoa")
    name = validate_name(ten_khoa, "Tên khoa")
    if code != existing["ma_khoa"]:
        if catalog_repository.count_khoa_references(conn, khoa_id) > 0:
            raise ConflictError("Không thể đổi mã khoa đã có chuyên ngành hoặc giảng viên tham chiếu.")
        if catalog_repository.get_khoa_by_code(conn, code) is not None:
            raise ConflictError(f"Mã khoa '{code}' đã tồn tại.")

    with transaction(conn):
        catalog_repository.update_khoa(conn, khoa_id, code, name)
        audit_service.record_event(
            conn,
            actor,
            action="SUA_KHOA",
            target_type="KHOA",
            target_id=khoa_id,
            target_code=code,
            detail=f"Cập nhật khoa {code} - {name}.",
        )


def delete_khoa(conn: sqlite3.Connection, actor: Actor, khoa_id: int) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_khoa_by_id(conn, khoa_id)
    if not existing:
        raise NotFoundError("Không tìm thấy khoa.")
    if catalog_repository.count_khoa_references(conn, khoa_id) > 0:
        raise ConflictError("Không thể xóa khoa đang được chuyên ngành hoặc giảng viên sử dụng.")
    with transaction(conn):
        catalog_repository.delete_khoa(conn, khoa_id)
        audit_service.record_event(
            conn,
            actor,
            action="XOA_KHOA",
            target_type="KHOA",
            target_id=khoa_id,
            target_code=existing["ma_khoa"],
            detail=f"Xóa khoa {existing['ma_khoa']} - {existing['ten_khoa']}.",
        )


# ======================== CHUYÊN NGÀNH ========================
def list_chuyen_nganh(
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
    items, total = catalog_repository.list_chuyen_nganh(
        conn,
        khoa_id=khoa_id,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    page, total_pages = _paginate_meta(total, page, per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def create_chuyen_nganh(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_cn: str | None,
    ten_cn: str | None,
    khoa_id: int,
) -> int:
    _require_admin(actor)
    code = validate_code(ma_cn, "Mã chuyên ngành")
    name = validate_name(ten_cn, "Tên chuyên ngành")
    if catalog_repository.get_khoa_by_id(conn, khoa_id) is None:
        raise NotFoundError("Khoa quản lý không tồn tại.")
    if catalog_repository.get_chuyen_nganh_by_code(conn, code) is not None:
        raise ConflictError(f"Mã chuyên ngành '{code}' đã tồn tại.")

    now_iso = utc_now_iso()
    with transaction(conn):
        new_id = catalog_repository.create_chuyen_nganh(conn, code, name, khoa_id, now_iso)
        audit_service.record_event(
            conn,
            actor,
            action="TAO_CHUYEN_NGANH",
            target_type="CHUYEN_NGANH",
            target_id=new_id,
            target_code=code,
            detail=f"Tạo chuyên ngành {code} - {name}.",
        )
    return new_id


def update_chuyen_nganh(
    conn: sqlite3.Connection,
    actor: Actor,
    cn_id: int,
    *,
    ma_cn: str | None,
    ten_cn: str | None,
    khoa_id: int,
) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_chuyen_nganh_by_id(conn, cn_id)
    if not existing:
        raise NotFoundError("Không tìm thấy chuyên ngành.")
    code = validate_code(ma_cn, "Mã chuyên ngành")
    name = validate_name(ten_cn, "Tên chuyên ngành")
    if catalog_repository.get_khoa_by_id(conn, khoa_id) is None:
        raise NotFoundError("Khoa quản lý không tồn tại.")

    refs = catalog_repository.count_chuyen_nganh_references(conn, cn_id)
    if refs > 0 and (code != existing["ma_cn"] or khoa_id != int(existing["khoa_id"])):
        raise ConflictError("Không thể đổi mã hoặc khoa của chuyên ngành đã có lớp chuyên ngành.")
    if code != existing["ma_cn"] and catalog_repository.get_chuyen_nganh_by_code(conn, code) is not None:
        raise ConflictError(f"Mã chuyên ngành '{code}' đã tồn tại.")

    with transaction(conn):
        catalog_repository.update_chuyen_nganh(conn, cn_id, code, name, khoa_id)
        audit_service.record_event(
            conn,
            actor,
            action="SUA_CHUYEN_NGANH",
            target_type="CHUYEN_NGANH",
            target_id=cn_id,
            target_code=code,
            detail=f"Cập nhật chuyên ngành {code} - {name}.",
        )


def delete_chuyen_nganh(conn: sqlite3.Connection, actor: Actor, cn_id: int) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_chuyen_nganh_by_id(conn, cn_id)
    if not existing:
        raise NotFoundError("Không tìm thấy chuyên ngành.")
    if catalog_repository.count_chuyen_nganh_references(conn, cn_id) > 0:
        raise ConflictError("Không thể xóa chuyên ngành đã có lớp chuyên ngành tham chiếu.")
    with transaction(conn):
        catalog_repository.delete_chuyen_nganh(conn, cn_id)
        audit_service.record_event(
            conn,
            actor,
            action="XOA_CHUYEN_NGANH",
            target_type="CHUYEN_NGANH",
            target_id=cn_id,
            target_code=existing["ma_cn"],
            detail=f"Xóa chuyên ngành {existing['ma_cn']}.",
        )


# ======================== KHÓA TUYỂN SINH ========================
def list_khoa_tuyen_sinh(
    conn: sqlite3.Connection, actor: Actor, *, search: str | None = None, page: int = 1, per_page: int = 20
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    items, total = catalog_repository.list_khoa_tuyen_sinh(
        conn, search=(search or "").strip() or None, limit=per_page, offset=(page - 1) * per_page
    )
    page, total_pages = _paginate_meta(total, page, per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def create_khoa_tuyen_sinh(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_khoa_ts: str | None,
    ten_khoa_ts: str | None,
    nam_nhap_hoc: int,
) -> int:
    _require_admin(actor)
    code = validate_code(ma_khoa_ts, "Mã khóa tuyển sinh")
    name = validate_name(ten_khoa_ts, "Tên khóa tuyển sinh")
    if nam_nhap_hoc < 1990 or nam_nhap_hoc > 2100:
        raise ValidationError("Năm nhập học phải nằm trong khoảng 1990–2100.")
    if catalog_repository.get_khoa_ts_by_code(conn, code) is not None:
        raise ConflictError(f"Mã khóa tuyển sinh '{code}' đã tồn tại.")

    now_iso = utc_now_iso()
    with transaction(conn):
        new_id = catalog_repository.create_khoa_tuyen_sinh(
            conn, code, name, nam_nhap_hoc, now_iso
        )
        audit_service.record_event(
            conn,
            actor,
            action="TAO_KHOA_TUYEN_SINH",
            target_type="KHOA_TUYEN_SINH",
            target_id=new_id,
            target_code=code,
            detail=f"Tạo khóa tuyển sinh {code} (năm {nam_nhap_hoc}).",
        )
    return new_id


def update_khoa_tuyen_sinh(
    conn: sqlite3.Connection,
    actor: Actor,
    kts_id: int,
    *,
    ma_khoa_ts: str | None,
    ten_khoa_ts: str | None,
    nam_nhap_hoc: int,
) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_khoa_ts_by_id(conn, kts_id)
    if not existing:
        raise NotFoundError("Không tìm thấy khóa tuyển sinh.")
    code = validate_code(ma_khoa_ts, "Mã khóa tuyển sinh")
    name = validate_name(ten_khoa_ts, "Tên khóa tuyển sinh")
    if nam_nhap_hoc < 1990 or nam_nhap_hoc > 2100:
        raise ValidationError("Năm nhập học phải nằm trong khoảng 1990–2100.")

    refs = catalog_repository.count_khoa_ts_references(conn, kts_id)
    if refs > 0 and (code != existing["ma_khoa_ts"] or nam_nhap_hoc != int(existing["nam_nhap_hoc"])):
        raise ConflictError("Không thể đổi mã hoặc năm nhập học của khóa tuyển sinh đã được sử dụng.")
    if code != existing["ma_khoa_ts"] and catalog_repository.get_khoa_ts_by_code(conn, code) is not None:
        raise ConflictError(f"Mã khóa tuyển sinh '{code}' đã tồn tại.")

    with transaction(conn):
        catalog_repository.update_khoa_tuyen_sinh(conn, kts_id, code, name, nam_nhap_hoc)
        audit_service.record_event(
            conn,
            actor,
            action="SUA_KHOA_TUYEN_SINH",
            target_type="KHOA_TUYEN_SINH",
            target_id=kts_id,
            target_code=code,
            detail=f"Cập nhật khóa tuyển sinh {code} - {name}.",
        )


def delete_khoa_tuyen_sinh(conn: sqlite3.Connection, actor: Actor, kts_id: int) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_khoa_ts_by_id(conn, kts_id)
    if not existing:
        raise NotFoundError("Không tìm thấy khóa tuyển sinh.")
    if catalog_repository.count_khoa_ts_references(conn, kts_id) > 0:
        raise ConflictError("Không thể xóa khóa tuyển sinh đã có lớp chuyên ngành hoặc lớp học phần.")
    with transaction(conn):
        catalog_repository.delete_khoa_tuyen_sinh(conn, kts_id)
        audit_service.record_event(
            conn,
            actor,
            action="XOA_KHOA_TUYEN_SINH",
            target_type="KHOA_TUYEN_SINH",
            target_id=kts_id,
            target_code=existing["ma_khoa_ts"],
            detail=f"Xóa khóa tuyển sinh {existing['ma_khoa_ts']}.",
        )


# ======================== LỚP CHUYÊN NGÀNH ========================
def list_lop_chuyen_nganh(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    khoa_ts_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_id: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    items, total = catalog_repository.list_lop_chuyen_nganh(
        conn,
        khoa_ts_id=khoa_ts_id,
        chuyen_nganh_id=chuyen_nganh_id,
        khoa_id=khoa_id,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    page, total_pages = _paginate_meta(total, page, per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def create_lop_chuyen_nganh(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_lop: str | None,
    ten_lop: str | None,
    chuyen_nganh_id: int,
    khoa_ts_id: int,
) -> int:
    _require_admin(actor)
    code = validate_code(ma_lop, "Mã lớp chuyên ngành")
    name = validate_name(ten_lop, "Tên lớp chuyên ngành")
    if catalog_repository.get_chuyen_nganh_by_id(conn, chuyen_nganh_id) is None:
        raise NotFoundError("Chuyên ngành không tồn tại.")
    if catalog_repository.get_khoa_ts_by_id(conn, khoa_ts_id) is None:
        raise NotFoundError("Khóa tuyển sinh không tồn tại.")
    if catalog_repository.get_lop_cn_by_code(conn, code) is not None:
        raise ConflictError(f"Mã lớp '{code}' đã tồn tại.")
    if catalog_repository.get_lop_cn_by_pair(conn, chuyen_nganh_id, khoa_ts_id) is not None:
        raise ConflictError("Mỗi chuyên ngành trong một khóa tuyển sinh chỉ được có một lớp chuyên ngành (D01).")

    now_iso = utc_now_iso()
    with transaction(conn):
        new_id = catalog_repository.create_lop_chuyen_nganh(
            conn, code, name, chuyen_nganh_id, khoa_ts_id, now_iso
        )
        audit_service.record_event(
            conn,
            actor,
            action="TAO_LOP_CHUYEN_NGANH",
            target_type="LOP_CHUYEN_NGANH",
            target_id=new_id,
            target_code=code,
            detail=f"Tạo lớp chuyên ngành {code} - {name}.",
        )
    return new_id


def update_lop_chuyen_nganh(
    conn: sqlite3.Connection,
    actor: Actor,
    lop_id: int,
    *,
    ma_lop: str | None,
    ten_lop: str | None,
    chuyen_nganh_id: int,
    khoa_ts_id: int,
) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_lop_cn_by_id(conn, lop_id)
    if not existing:
        raise NotFoundError("Không tìm thấy lớp chuyên ngành.")
    code = validate_code(ma_lop, "Mã lớp chuyên ngành")
    name = validate_name(ten_lop, "Tên lớp chuyên ngành")
    if catalog_repository.get_chuyen_nganh_by_id(conn, chuyen_nganh_id) is None:
        raise NotFoundError("Chuyên ngành không tồn tại.")
    if catalog_repository.get_khoa_ts_by_id(conn, khoa_ts_id) is None:
        raise NotFoundError("Khóa tuyển sinh không tồn tại.")

    in_use = (
        catalog_repository.count_lop_cn_students(conn, lop_id)
        + catalog_repository.count_lop_cn_lhp(conn, lop_id)
    ) > 0
    if in_use and (
        code != existing["ma_lop"]
        or chuyen_nganh_id != int(existing["chuyen_nganh_id"])
        or khoa_ts_id != int(existing["khoa_ts_id"])
    ):
        raise ConflictError("Không thể thay đổi mã, chuyên ngành hoặc khóa của lớp đã có học viên hoặc lớp học phần.")

    if code != existing["ma_lop"] and catalog_repository.get_lop_cn_by_code(conn, code) is not None:
        raise ConflictError(f"Mã lớp '{code}' đã tồn tại.")

    pair_row = catalog_repository.get_lop_cn_by_pair(conn, chuyen_nganh_id, khoa_ts_id)
    if pair_row is not None and int(pair_row["id"]) != lop_id:
        raise ConflictError("Cặp chuyên ngành và khóa tuyển sinh này đã có lớp chuyên ngành.")

    with transaction(conn):
        catalog_repository.update_lop_chuyen_nganh(
            conn, lop_id, code, name, chuyen_nganh_id, khoa_ts_id
        )
        audit_service.record_event(
            conn,
            actor,
            action="SUA_LOP_CHUYEN_NGANH",
            target_type="LOP_CHUYEN_NGANH",
            target_id=lop_id,
            target_code=code,
            detail=f"Cập nhật lớp chuyên ngành {code} - {name}.",
        )


def delete_lop_chuyen_nganh(conn: sqlite3.Connection, actor: Actor, lop_id: int) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_lop_cn_by_id(conn, lop_id)
    if not existing:
        raise NotFoundError("Không tìm thấy lớp chuyên ngành.")
    if (
        catalog_repository.count_lop_cn_students(conn, lop_id) > 0
        or catalog_repository.count_lop_cn_lhp(conn, lop_id) > 0
    ):
        raise ConflictError("Không thể xóa lớp chuyên ngành đã có học viên hoặc lớp học phần.")
    with transaction(conn):
        catalog_repository.delete_lop_chuyen_nganh(conn, lop_id)
        audit_service.record_event(
            conn,
            actor,
            action="XOA_LOP_CHUYEN_NGANH",
            target_type="LOP_CHUYEN_NGANH",
            target_id=lop_id,
            target_code=existing["ma_lop"],
            detail=f"Xóa lớp chuyên ngành {existing['ma_lop']}.",
        )


# ======================== MÔN HỌC ========================
def list_mon_hoc(
    conn: sqlite3.Connection, actor: Actor, *, search: str | None = None, page: int = 1, per_page: int = 20
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    items, total = catalog_repository.list_mon_hoc(
        conn, search=(search or "").strip() or None, limit=per_page, offset=(page - 1) * per_page
    )
    page, total_pages = _paginate_meta(total, page, per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def create_mon_hoc(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ma_mon: str | None,
    ten_mon: str | None,
    so_tin_chi: int,
) -> int:
    _require_admin(actor)
    code = validate_code(ma_mon, "Mã môn học")
    name = validate_name(ten_mon, "Tên môn học")
    if so_tin_chi <= 0 or so_tin_chi > 30:
        raise ValidationError("Số tín chỉ phải là số nguyên dương (1–30).")
    if catalog_repository.get_mon_hoc_by_code(conn, code) is not None:
        raise ConflictError(f"Mã môn học '{code}' đã tồn tại.")

    now_iso = utc_now_iso()
    with transaction(conn):
        new_id = catalog_repository.create_mon_hoc(conn, code, name, so_tin_chi, now_iso)
        audit_service.record_event(
            conn,
            actor,
            action="TAO_MON_HOC",
            target_type="MON_HOC",
            target_id=new_id,
            target_code=code,
            detail=f"Tạo môn học {code} - {name} ({so_tin_chi} TC).",
        )
    return new_id


def update_mon_hoc(
    conn: sqlite3.Connection,
    actor: Actor,
    mon_id: int,
    *,
    ma_mon: str | None,
    ten_mon: str | None,
    so_tin_chi: int,
) -> None:
    """Cho phép sửa số tín chỉ danh mục; giữ nguyên tín chỉ snapshot trên LHP đã tạo (D23, BRL-09)."""
    _require_admin(actor)
    existing = catalog_repository.get_mon_hoc_by_id(conn, mon_id)
    if not existing:
        raise NotFoundError("Không tìm thấy môn học.")
    code = validate_code(ma_mon, "Mã môn học")
    name = validate_name(ten_mon, "Tên môn học")
    if so_tin_chi <= 0 or so_tin_chi > 30:
        raise ValidationError("Số tín chỉ phải là số nguyên dương (1–30).")

    if code != existing["ma_mon"]:
        if catalog_repository.count_mon_hoc_references(conn, mon_id) > 0:
            raise ConflictError("Không thể đổi mã môn học đã mở lớp học phần.")
        if catalog_repository.get_mon_hoc_by_code(conn, code) is not None:
            raise ConflictError(f"Mã môn học '{code}' đã tồn tại.")

    with transaction(conn):
        catalog_repository.update_mon_hoc(conn, mon_id, code, name, so_tin_chi)
        audit_service.record_event(
            conn,
            actor,
            action="SUA_MON_HOC",
            target_type="MON_HOC",
            target_id=mon_id,
            target_code=code,
            detail=f"Cập nhật môn học {code} - {name} ({so_tin_chi} TC; không đổi LHP lịch sử).",
        )


def delete_mon_hoc(conn: sqlite3.Connection, actor: Actor, mon_id: int) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_mon_hoc_by_id(conn, mon_id)
    if not existing:
        raise NotFoundError("Không tìm thấy môn học.")
    if catalog_repository.count_mon_hoc_references(conn, mon_id) > 0:
        raise ConflictError("Không thể xóa môn học đã có lớp học phần tham chiếu.")
    with transaction(conn):
        catalog_repository.delete_mon_hoc(conn, mon_id)
        audit_service.record_event(
            conn,
            actor,
            action="XOA_MON_HOC",
            target_type="MON_HOC",
            target_id=mon_id,
            target_code=existing["ma_mon"],
            detail=f"Xóa môn học {existing['ma_mon']}.",
        )


# ======================== HỌC KỲ ========================
def list_hoc_ky(
    conn: sqlite3.Connection, actor: Actor, *, search: str | None = None, page: int = 1, per_page: int = 20
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    items, total = catalog_repository.list_hoc_ky(
        conn, search=(search or "").strip() or None, limit=per_page, offset=(page - 1) * per_page
    )
    page, total_pages = _paginate_meta(total, page, per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def create_hoc_ky(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    nam_bat_dau: int,
    so_hoc_ky: int,
    ngay_bat_dau: str | None,
    ngay_ket_thuc: str | None,
    han_khoa_diem_local: str | None,
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> int:
    _require_admin(actor)
    if nam_bat_dau < 1990 or nam_bat_dau > 2100:
        raise ValidationError("Năm bắt đầu năm học phải nằm trong khoảng 1990–2100.")
    if so_hoc_ky not in (1, 2):
        raise ValidationError("Hệ thống chỉ có 2 học kỳ cố định: HK1 hoặc HK2 (D25).")

    bd = validate_iso_date(ngay_bat_dau, "Ngày bắt đầu")
    kt = validate_iso_date(ngay_ket_thuc, "Ngày kết thúc")
    if kt <= bd:
        raise ValidationError("Ngày kết thúc phải sau ngày bắt đầu.")

    if not (han_khoa_diem_local or "").strip():
        raise ValidationError("Hạn khóa điểm không được để trống.")
    try:
        han_utc = local_datetime_to_utc_iso(han_khoa_diem_local.strip(), tz_name)
    except ValueError as exc:
        raise ValidationError("Hạn khóa điểm không đúng định dạng ngày/giờ.") from exc

    if han_utc < bd:
        raise ValidationError("Hạn khóa điểm không được trước ngày bắt đầu học kỳ.")

    if catalog_repository.get_hoc_ky_by_year_term(conn, nam_bat_dau, so_hoc_ky) is not None:
        raise ConflictError(f"Học kỳ HK{so_hoc_ky} năm học {nam_bat_dau}-{nam_bat_dau + 1} đã tồn tại.")

    now_iso = utc_now_iso()
    with transaction(conn):
        new_id = catalog_repository.create_hoc_ky(
            conn, nam_bat_dau, so_hoc_ky, bd, kt, han_utc, now_iso
        )
        audit_service.record_event(
            conn,
            actor,
            action="TAO_HOC_KY",
            target_type="HOC_KY",
            target_id=new_id,
            target_code=f"{nam_bat_dau}-{nam_bat_dau + 1}-HK{so_hoc_ky}",
            detail=f"Tạo học kỳ HK{so_hoc_ky} ({nam_bat_dau}-{nam_bat_dau + 1}), hạn khóa {han_utc}.",
        )
    return new_id


def update_hoc_ky(
    conn: sqlite3.Connection,
    actor: Actor,
    hk_id: int,
    *,
    nam_bat_dau: int,
    so_hoc_ky: int,
    ngay_bat_dau: str | None,
    ngay_ket_thuc: str | None,
    han_khoa_diem_local: str | None,
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_hoc_ky_by_id(conn, hk_id)
    if not existing:
        raise NotFoundError("Không tìm thấy học kỳ.")

    if nam_bat_dau < 1990 or nam_bat_dau > 2100:
        raise ValidationError("Năm bắt đầu năm học phải nằm trong khoảng 1990–2100.")
    if so_hoc_ky not in (1, 2):
        raise ValidationError("Hệ thống chỉ có 2 học kỳ cố định: HK1 hoặc HK2 (D25).")

    bd = validate_iso_date(ngay_bat_dau, "Ngày bắt đầu")
    kt = validate_iso_date(ngay_ket_thuc, "Ngày kết thúc")
    if kt <= bd:
        raise ValidationError("Ngày kết thúc phải sau ngày bắt đầu.")

    if not (han_khoa_diem_local or "").strip():
        raise ValidationError("Hạn khóa điểm không được để trống.")
    try:
        han_utc = local_datetime_to_utc_iso(han_khoa_diem_local.strip(), tz_name)
    except ValueError as exc:
        raise ValidationError("Hạn khóa điểm không đúng định dạng ngày/giờ.") from exc

    if han_utc < bd:
        raise ValidationError("Hạn khóa điểm không được trước ngày bắt đầu học kỳ.")

    in_use = catalog_repository.count_hoc_ky_references(conn, hk_id) > 0
    if in_use:
        # Không gia hạn bằng sửa hạn khi đã dùng (D11, P02)
        if han_utc != existing["han_khoa_diem"]:
            raise ConflictError("Không thể thay đổi hạn khóa điểm của học kỳ đã có lớp học phần (không gia hạn).")
        if (
            nam_bat_dau != int(existing["nam_bat_dau"])
            or so_hoc_ky != int(existing["so_hoc_ky"])
            or bd != existing["ngay_bat_dau"]
            or kt != existing["ngay_ket_thuc"]
        ):
            raise ConflictError("Không thể thay đổi năm học, số kỳ hoặc mốc thời gian của học kỳ đã có lớp học phần.")

    if parse_utc_iso(existing["han_khoa_diem"]) <= utc_now() and han_utc > existing["han_khoa_diem"]:
        raise ConflictError("Không thể gia hạn hạn khóa điểm đã qua.")

    dup = catalog_repository.get_hoc_ky_by_year_term(conn, nam_bat_dau, so_hoc_ky)
    if dup is not None and int(dup["id"]) != hk_id:
        raise ConflictError(f"Học kỳ HK{so_hoc_ky} năm học {nam_bat_dau}-{nam_bat_dau + 1} đã tồn tại.")

    with transaction(conn):
        catalog_repository.update_hoc_ky(
            conn,
            hk_id,
            nam_bat_dau=nam_bat_dau,
            so_hoc_ky=so_hoc_ky,
            ngay_bat_dau=bd,
            ngay_ket_thuc=kt,
            han_khoa_diem=han_utc,
        )
        audit_service.record_event(
            conn,
            actor,
            action="SUA_HOC_KY",
            target_type="HOC_KY",
            target_id=hk_id,
            target_code=f"{nam_bat_dau}-{nam_bat_dau + 1}-HK{so_hoc_ky}",
            detail=f"Cập nhật học kỳ HK{so_hoc_ky} ({nam_bat_dau}-{nam_bat_dau + 1}).",
        )


def delete_hoc_ky(conn: sqlite3.Connection, actor: Actor, hk_id: int) -> None:
    _require_admin(actor)
    existing = catalog_repository.get_hoc_ky_by_id(conn, hk_id)
    if not existing:
        raise NotFoundError("Không tìm thấy học kỳ.")
    if catalog_repository.count_hoc_ky_references(conn, hk_id) > 0:
        raise ConflictError("Không thể xóa học kỳ đã có lớp học phần tham chiếu.")
    with transaction(conn):
        catalog_repository.delete_hoc_ky(conn, hk_id)
        audit_service.record_event(
            conn,
            actor,
            action="XOA_HOC_KY",
            target_type="HOC_KY",
            target_id=hk_id,
            target_code=f"{existing['nam_hoc']}-{existing['ten_hoc_ky']}",
            detail=f"Xóa học kỳ {existing['ten_hoc_ky']} ({existing['nam_hoc']}).",
        )
