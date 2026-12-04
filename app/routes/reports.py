from __future__ import annotations

from flask import Blueprint, current_app, render_template, request

from app.db import get_db
from app.repositories import catalog_repository, report_repository
from app.routes.helpers import get_page_arg, parse_optional_int
from app.security import current_actor, login_required, roles_required
from app.services import profile_service, report_service

reports_bp = Blueprint("reports", __name__)


def _has_lookup_query() -> bool:
    return bool(
        request.args.get("submitted")
        or any(
            request.args.get(k)
            for k in (
                "khoa_id",
                "chuyen_nganh_id",
                "khoa_ts_id",
                "lop_cn_id",
                "hoc_ky_id",
                "nam_bat_dau",
                "so_hoc_ky",
                "mon_hoc_id",
                "trang_thai_diem",
                "search",
                "page",
            )
        )
    )


@reports_bp.route("/lookup")
@roles_required("ADMIN", "LECTURER")
def lookup():
    """Trang tra cứu điểm gộp chung (theo Học viên/Lớp CN hoặc theo Lớp học phần); không hiển thị trước."""
    actor = current_actor()
    assert actor is not None
    conn = get_db()

    mode = request.args.get("mode", "student").strip()
    if mode not in ("student", "lhp"):
        mode = "student"

    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    chuyen_nganh_id = parse_optional_int(request.args.get("chuyen_nganh_id"))
    khoa_ts_id = parse_optional_int(request.args.get("khoa_ts_id"))
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    nam_bat_dau = parse_optional_int(request.args.get("nam_bat_dau"))
    so_hoc_ky = parse_optional_int(request.args.get("so_hoc_ky"))
    hoc_ky_id = parse_optional_int(request.args.get("hoc_ky_id"))
    mon_hoc_id = parse_optional_int(request.args.get("mon_hoc_id"))
    trang_thai_diem = request.args.get("trang_thai_diem", "").strip()
    search = request.args.get("search", "").strip()
    has_query = _has_lookup_query()

    data = None
    if has_query:
        if mode == "lhp":
            data = report_service.list_lhp_for_transcript(
                conn,
                actor,
                hoc_ky_id=hoc_ky_id,
                nam_bat_dau=nam_bat_dau,
                so_hoc_ky=so_hoc_ky,
                khoa_ts_id=khoa_ts_id,
                mon_hoc_id=mon_hoc_id,
                trang_thai_diem=trang_thai_diem or None,
                search=search or None,
                page=get_page_arg(),
                per_page=current_app.config["ITEMS_PER_PAGE"],
            )
        else:
            data = report_service.get_class_transcript(
                conn,
                actor,
                khoa_id=khoa_id,
                chuyen_nganh_id=chuyen_nganh_id,
                khoa_ts_id=khoa_ts_id,
                lop_cn_id=lop_cn_id,
                hoc_ky_id=hoc_ky_id,
                nam_bat_dau=nam_bat_dau,
                so_hoc_ky=so_hoc_ky,
                search=search or None,
                page=get_page_arg(),
                per_page=current_app.config["ITEMS_PER_PAGE"],
            )

    return render_template(
        "reports/lookup.html",
        mode=mode,
        has_query=has_query,
        data=data,
        khoas=catalog_repository.list_khoa(conn),
        majors=catalog_repository.list_chuyen_nganh(conn),
        cohorts=catalog_repository.list_khoa_tuyen_sinh(conn),
        classes=catalog_repository.list_lop_chuyen_nganh(conn),
        academic_years=report_repository.list_distinct_academic_years(conn),
        subjects=catalog_repository.list_mon_hoc(conn),
        status_labels=profile_service.STUDENT_STATUS_LABELS,
        filters={
            "mode": mode,
            "submitted": "1" if has_query else "",
            "khoa_id": khoa_id,
            "chuyen_nganh_id": chuyen_nganh_id,
            "khoa_ts_id": khoa_ts_id,
            "lop_cn_id": lop_cn_id,
            "nam_bat_dau": nam_bat_dau,
            "so_hoc_ky": so_hoc_ky,
            "hoc_ky_id": hoc_ky_id,
            "mon_hoc_id": mon_hoc_id,
            "trang_thai_diem": trang_thai_diem,
            "search": search,
        },
    )


@reports_bp.route("/lhp")
@roles_required("ADMIN", "LECTURER")
def lhp_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    hoc_ky_id = parse_optional_int(request.args.get("hoc_ky_id"))
    mon_hoc_id = parse_optional_int(request.args.get("mon_hoc_id"))
    trang_thai_diem = request.args.get("trang_thai_diem", "").strip()
    search = request.args.get("search", "").strip()

    data = report_service.list_lhp_for_transcript(
        conn,
        actor,
        hoc_ky_id=hoc_ky_id,
        mon_hoc_id=mon_hoc_id,
        trang_thai_diem=trang_thai_diem or None,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "reports/lhp_list.html",
        data=data,
        semesters=catalog_repository.list_hoc_ky(conn),
        subjects=catalog_repository.list_mon_hoc(conn),
        filters={
            "hoc_ky_id": hoc_ky_id,
            "mon_hoc_id": mon_hoc_id,
            "trang_thai_diem": trang_thai_diem,
            "search": search,
        },
    )


@reports_bp.route("/lhp/<int:lhp_id>")
@roles_required("ADMIN", "LECTURER")
def lhp_transcript(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    search = request.args.get("search", "").strip()
    data = report_service.get_lhp_transcript(
        conn,
        actor,
        lhp_id,
        lop_cn_id=lop_cn_id,
        search=search or None,
        page=get_page_arg(),
        per_page=50,
    )
    return render_template(
        "reports/lhp_transcript.html",
        data=data,
        filters={"lop_cn_id": lop_cn_id, "search": search},
    )


@reports_bp.route("/class-transcript")
@roles_required("ADMIN", "LECTURER")
def class_transcript():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    chuyen_nganh_id = parse_optional_int(request.args.get("chuyen_nganh_id"))
    khoa_ts_id = parse_optional_int(request.args.get("khoa_ts_id"))
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    hoc_ky_id = parse_optional_int(request.args.get("hoc_ky_id"))
    nam_bat_dau = parse_optional_int(request.args.get("nam_bat_dau"))
    so_hoc_ky = parse_optional_int(request.args.get("so_hoc_ky"))
    search = request.args.get("search", "").strip()
    has_query = _has_lookup_query()

    data = None
    if has_query:
        data = report_service.get_class_transcript(
            conn,
            actor,
            khoa_id=khoa_id,
            chuyen_nganh_id=chuyen_nganh_id,
            khoa_ts_id=khoa_ts_id,
            lop_cn_id=lop_cn_id,
            hoc_ky_id=hoc_ky_id,
            nam_bat_dau=nam_bat_dau,
            so_hoc_ky=so_hoc_ky,
            search=search or None,
            page=get_page_arg(),
            per_page=current_app.config["ITEMS_PER_PAGE"],
        )

    return render_template(
        "reports/class_transcript.html",
        has_query=has_query,
        data=data,
        khoas=catalog_repository.list_khoa(conn),
        majors=catalog_repository.list_chuyen_nganh(conn),
        cohorts=catalog_repository.list_khoa_tuyen_sinh(conn),
        classes=catalog_repository.list_lop_chuyen_nganh(conn),
        academic_years=report_repository.list_distinct_academic_years(conn),
        semesters=catalog_repository.list_hoc_ky(conn),
        status_labels=profile_service.STUDENT_STATUS_LABELS,
        filters={
            "submitted": "1" if has_query else "",
            "khoa_id": khoa_id,
            "chuyen_nganh_id": chuyen_nganh_id,
            "khoa_ts_id": khoa_ts_id,
            "lop_cn_id": lop_cn_id,
            "hoc_ky_id": hoc_ky_id,
            "nam_bat_dau": nam_bat_dau,
            "so_hoc_ky": so_hoc_ky,
            "search": search,
        },
    )


@reports_bp.route("/students")
@roles_required("ADMIN", "LECTURER")
def students_directory():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    chuyen_nganh_id = parse_optional_int(request.args.get("chuyen_nganh_id"))
    khoa_ts_id = parse_optional_int(request.args.get("khoa_ts_id"))
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    search = request.args.get("search", "").strip()

    data = report_service.list_students_for_transcript(
        conn,
        actor,
        khoa_id=khoa_id,
        chuyen_nganh_id=chuyen_nganh_id,
        khoa_ts_id=khoa_ts_id,
        lop_cn_id=lop_cn_id,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "reports/students_directory.html",
        data=data,
        khoas=catalog_repository.list_khoa(conn),
        majors=catalog_repository.list_chuyen_nganh(conn, khoa_id=khoa_id),
        cohorts=catalog_repository.list_khoa_tuyen_sinh(conn),
        classes=catalog_repository.list_lop_chuyen_nganh(
            conn, khoa_ts_id=khoa_ts_id, chuyen_nganh_id=chuyen_nganh_id, khoa_id=khoa_id
        ),
        status_labels=profile_service.STUDENT_STATUS_LABELS,
        filters={
            "khoa_id": khoa_id,
            "chuyen_nganh_id": chuyen_nganh_id,
            "khoa_ts_id": khoa_ts_id,
            "lop_cn_id": lop_cn_id,
            "search": search,
        },
    )


@reports_bp.route("/student")
@login_required
def my_transcript():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    data = report_service.get_student_transcript(conn, actor, requested_sinh_vien_id=None)
    return render_template(
        "reports/student_transcript.html",
        data=data,
        status_labels=profile_service.STUDENT_STATUS_LABELS,
    )


@reports_bp.route("/student/<int:sv_id>")
@login_required
def student_transcript(sv_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    data = report_service.get_student_transcript(conn, actor, requested_sinh_vien_id=sv_id)
    return render_template(
        "reports/student_transcript.html",
        data=data,
        status_labels=profile_service.STUDENT_STATUS_LABELS,
    )
