from __future__ import annotations

import sqlite3
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.errors import AuthorizationError, NotFoundError
from app.repositories import catalog_repository, course_repository, report_repository
from app.security import Actor
from app.validators import xep_loai_from_gpa_100


def compute_weighted_gpa(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Tính ĐTB có trọng số tín chỉ snapshot bằng Decimal HALF_UP 2 chữ số (FR-35, FR-36, BRL-22).
    Chỉ dùng các kết quả có đủ điểm (diem_tk_100 is not None).
    """
    numerator_100 = 0
    graded_credits = 0
    passed_credits = 0

    for r in rows:
        tk = r.get("diem_tk_100")
        if tk is None:
            continue
        tc = int(r["so_tin_chi_snapshot"])
        numerator_100 += int(tk) * tc
        graded_credits += tc
        if r.get("dat") == 1:
            passed_credits += tc

    if graded_credits == 0:
        return {
            "gpa": None,
            "gpa_str": "Chưa có điểm",
            "graded_credits": 0,
            "passed_credits": 0,
            "xep_loai": "Chưa xác định",
        }

    gpa = (Decimal(numerator_100) / (Decimal(graded_credits) * Decimal("100"))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return {
        "gpa": gpa,
        "gpa_str": f"{gpa:.2f}",
        "graded_credits": graded_credits,
        "passed_credits": passed_credits,
        "xep_loai": xep_loai_from_gpa_100(gpa),
    }


def _require_staff(actor: Actor) -> None:
    if actor.role not in ("ADMIN", "LECTURER"):
        raise AuthorizationError("Chỉ Quản trị viên hoặc Giảng viên mới được tra cứu bảng điểm này.")


def list_lhp_for_transcript(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    hoc_ky_id: int | None = None,
    nam_bat_dau: int | None = None,
    so_hoc_ky: int | None = None,
    khoa_ts_id: int | None = None,
    mon_hoc_id: int | None = None,
    trang_thai_diem: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    _require_staff(actor)
    page = max(1, page)
    items, total = report_repository.list_lhp_for_transcript(
        conn,
        hoc_ky_id=hoc_ky_id,
        nam_bat_dau=nam_bat_dau,
        so_hoc_ky=so_hoc_ky,
        khoa_ts_id=khoa_ts_id,
        mon_hoc_id=mon_hoc_id,
        trang_thai_diem=trang_thai_diem,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def get_lhp_transcript(
    conn: sqlite3.Connection,
    actor: Actor,
    lhp_id: int,
    *,
    lop_cn_id: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    """Bảng điểm lớp học phần (FR-32): Admin & Giảng viên đọc toàn học viện (D15)."""
    _require_staff(actor)
    lhp = course_repository.get_by_id(conn, lhp_id)
    if not lhp:
        raise NotFoundError("Không tìm thấy lớp học phần.")

    page = max(1, page)
    rows, total, summary = report_repository.get_lhp_transcript_rows(
        conn,
        lhp_id,
        lop_cn_id=lop_cn_id,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    student_classes = report_repository.list_lhp_distinct_student_classes(conn, lhp_id)
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "lhp": lhp,
        "rows": rows,
        "summary": summary,
        "student_classes": student_classes,
        "total": total,
        "page": page,
        "total_pages": total_pages,
    }


def get_class_transcript(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    khoa_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_ts_id: int | None = None,
    lop_cn_id: int | None = None,
    hoc_ky_id: int | None = None,
    nam_bat_dau: int | None = None,
    so_hoc_ky: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    """
    Bảng điểm lớp chuyên ngành / tra cứu điểm tổng hợp (FR-33):
    - Hiển thị đầy đủ mọi học viên trong lớp kể cả chưa ghi danh/chưa có điểm
    - Hỗ trợ lọc theo học kỳ cụ thể, năm học, hoặc HK1/HK2 + ĐTB tích lũy toàn khóa
    - Không chứa PII nhạy cảm (NFR-05)
    """
    _require_staff(actor)
    page = max(1, page)
    selected_class = (
        catalog_repository.get_lop_cn_by_id(conn, lop_cn_id) if lop_cn_id else None
    )

    resolved_hk = None
    if hoc_ky_id is not None:
        resolved_hk = catalog_repository.get_hoc_ky_by_id(conn, hoc_ky_id)
    elif nam_bat_dau is not None and so_hoc_ky in (1, 2):
        resolved_hk = catalog_repository.get_hoc_ky_by_year_term(conn, nam_bat_dau, so_hoc_ky)

    term_label: str | None = None
    if resolved_hk is not None:
        term_label = f"ĐTB {resolved_hk['ten_hoc_ky']} ({resolved_hk['nam_hoc']})"
    elif nam_bat_dau is not None:
        term_label = f"ĐTB năm {nam_bat_dau}-{nam_bat_dau + 1}"
    elif so_hoc_ky in (1, 2):
        term_label = f"ĐTB HK{so_hoc_ky}"

    students, total = report_repository.list_students_public_directory(
        conn,
        khoa_id=khoa_id,
        chuyen_nganh_id=chuyen_nganh_id,
        khoa_ts_id=khoa_ts_id,
        lop_cn_id=lop_cn_id,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )

    sv_ids = [int(s["id"]) for s in students]
    all_enrollments = report_repository.fetch_enrollments_for_students(conn, sv_ids)
    by_sv: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in all_enrollments:
        by_sv[int(row["sinh_vien_id"])].append(row)

    rows: list[dict[str, Any]] = []
    for sv in students:
        sv_id = int(sv["id"])
        sv_all = by_sv.get(sv_id, [])
        official_rows = [r for r in sv_all if int(r["is_official"]) == 1]
        cum_metrics = compute_weighted_gpa(official_rows)

        if resolved_hk is not None:
            hk_target = int(resolved_hk["id"])
            displayed = [r for r in sv_all if int(r["hoc_ky_id"]) == hk_target]
            term_metrics = compute_weighted_gpa(displayed)
        elif nam_bat_dau is not None:
            displayed = [r for r in sv_all if int(r["nam_bat_dau"]) == nam_bat_dau]
            term_metrics = compute_weighted_gpa(displayed)
        elif so_hoc_ky in (1, 2):
            displayed = [r for r in sv_all if int(r["so_hoc_ky"]) == so_hoc_ky]
            term_metrics = compute_weighted_gpa(displayed)
        else:
            displayed = sv_all
            term_metrics = None

        rows.append(
            {
                "student": sv,
                "enrollments": displayed,
                "term_metrics": term_metrics,
                "cumulative_metrics": cum_metrics,
            }
        )

    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "selected_class": selected_class,
        "selected_semester": resolved_hk,
        "term_label": term_label,
        "rows": rows,
        "total": total,
        "page": page,
        "total_pages": total_pages,
    }


def list_students_for_transcript(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    khoa_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_ts_id: int | None = None,
    lop_cn_id: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    _require_staff(actor)
    page = max(1, page)
    items, total = report_repository.list_students_public_directory(
        conn,
        khoa_id=khoa_id,
        chuyen_nganh_id=chuyen_nganh_id,
        khoa_ts_id=khoa_ts_id,
        lop_cn_id=lop_cn_id,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def get_student_transcript(
    conn: sqlite3.Connection,
    actor: Actor,
    requested_sinh_vien_id: int | None = None,
) -> dict[str, Any]:
    """
    Bảng điểm cá nhân (FR-34, FR-35, FR-36):
    - Học viên: luôn lấy actor.sinh_vien_id từ session; từ chối nếu cố truy cập ID người khác.
    - Admin/Giảng viên: xem được bảng điểm bất kỳ học viên nào (không lộ PII liên hệ).
    """
    if actor.role == "STUDENT":
        if actor.sinh_vien_id is None:
            raise AuthorizationError("Tài khoản chưa liên kết hồ sơ học viên.")
        if (
            requested_sinh_vien_id is not None
            and int(requested_sinh_vien_id) != int(actor.sinh_vien_id)
        ):
            raise AuthorizationError("Học viên chỉ được xem bảng điểm cá nhân của chính mình.")
        target_sv_id = int(actor.sinh_vien_id)
    elif actor.role in ("ADMIN", "LECTURER"):
        if requested_sinh_vien_id is None:
            raise NotFoundError("Vui lòng chọn học viên cần xem bảng điểm.")
        target_sv_id = int(requested_sinh_vien_id)
    else:
        raise AuthorizationError("Bạn không có quyền xem bảng điểm cá nhân.")

    student = report_repository.get_student_public_header(conn, target_sv_id)
    if not student:
        raise NotFoundError("Không tìm thấy học viên.")

    all_rows = report_repository.fetch_enrollments_for_students(conn, [target_sv_id])
    official_rows = [r for r in all_rows if int(r["is_official"]) == 1]
    cumulative = compute_weighted_gpa(official_rows)

    # Gom nhóm theo học kỳ giữ nguyên thứ tự thời gian tăng dần
    semesters_map: dict[int, dict[str, Any]] = {}
    for row in all_rows:
        hk_id = int(row["hoc_ky_id"])
        if hk_id not in semesters_map:
            semesters_map[hk_id] = {
                "hoc_ky_id": hk_id,
                "nam_hoc": row["nam_hoc"],
                "ten_hoc_ky": row["ten_hoc_ky"],
                "rows": [],
            }
        semesters_map[hk_id]["rows"].append(row)

    semester_blocks: list[dict[str, Any]] = []
    for block in semesters_map.values():
        metrics = compute_weighted_gpa(block["rows"])
        semester_blocks.append(
            {
                "hoc_ky_id": block["hoc_ky_id"],
                "nam_hoc": block["nam_hoc"],
                "ten_hoc_ky": block["ten_hoc_ky"],
                "rows": block["rows"],
                "metrics": metrics,
            }
        )

    return {
        "student": student,
        "cumulative": cumulative,
        "semesters": semester_blocks,
    }
