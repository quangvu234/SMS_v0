from __future__ import annotations

from flask import current_app, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.errors import AppError
from app.repositories import catalog_repository, grade_repository, profile_repository
from app.routes.admin import admin_bp
from app.routes.helpers import get_page_arg, parse_optional_int, parse_required_int
from app.security import current_actor, roles_required
from app.services import course_service, enrollment_service, grade_service


@admin_bp.route("/lop-hoc-phan")
@roles_required("ADMIN")
def lhp_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    hoc_ky_id = parse_optional_int(request.args.get("hoc_ky_id"))
    mon_hoc_id = parse_optional_int(request.args.get("mon_hoc_id"))
    giang_vien_id = parse_optional_int(request.args.get("giang_vien_id"))
    trang_thai_diem = request.args.get("trang_thai_diem", "").strip()
    search = request.args.get("search", "").strip()

    data = course_service.list_courses(
        conn,
        actor,
        hoc_ky_id=hoc_ky_id,
        mon_hoc_id=mon_hoc_id,
        giang_vien_id=giang_vien_id,
        trang_thai_diem=trang_thai_diem or None,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "admin/courses/list.html",
        data=data,
        semesters=catalog_repository.list_hoc_ky(conn),
        subjects=catalog_repository.list_mon_hoc(conn),
        lecturers=profile_repository.list_giang_vien(conn, limit=None),
        filters={
            "hoc_ky_id": hoc_ky_id,
            "mon_hoc_id": mon_hoc_id,
            "giang_vien_id": giang_vien_id,
            "trang_thai_diem": trang_thai_diem,
            "search": search,
        },
    )


@admin_bp.route("/lop-hoc-phan/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def lhp_create():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    subjects = catalog_repository.list_mon_hoc(conn)
    semesters = catalog_repository.list_hoc_ky(conn)
    lecturers = profile_repository.list_giang_vien(conn, limit=None)
    classes = catalog_repository.list_lop_chuyen_nganh(conn)

    if request.method == "POST":
        raw_lop_ids = request.form.getlist("lop_cn_ids")
        try:
            mon_hoc_id = parse_required_int(request.form.get("mon_hoc_id"), "Môn học")
            hoc_ky_id = parse_required_int(request.form.get("hoc_ky_id"), "Học kỳ")
            giang_vien_id = parse_required_int(request.form.get("giang_vien_id"), "Giảng viên phụ trách")
            lop_cn_ids = [parse_required_int(x, "Lớp chuyên ngành") for x in raw_lop_ids]

            res = course_service.create_course(
                conn,
                actor,
                ma_lhp=request.form.get("ma_lhp"),
                mon_hoc_id=mon_hoc_id,
                hoc_ky_id=hoc_ky_id,
                giang_vien_id=giang_vien_id,
                lop_cn_ids=lop_cn_ids,
                tz_name=current_app.config["APP_TIMEZONE"],
            )
            flash(
                f"Đã tạo lớp học phần {res['ma_lhp']} và tự động ghi danh {res['enrolled_count']} học viên.",
                "success",
            )
            return redirect(url_for("admin.lhp_detail", lhp_id=res["lhp_id"]))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template(
                "admin/courses/create.html",
                form=request.form,
                selected_lop_ids=set(raw_lop_ids),
                subjects=subjects,
                semesters=semesters,
                lecturers=lecturers,
                classes=classes,
            ), exc.status_code

    return render_template(
        "admin/courses/create.html",
        form={},
        selected_lop_ids=set(),
        subjects=subjects,
        semesters=semesters,
        lecturers=lecturers,
        classes=classes,
    )


@admin_bp.route("/lop-hoc-phan/<int:lhp_id>")
@roles_required("ADMIN")
def lhp_detail(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    data = course_service.get_course_detail(conn, actor, lhp_id, lop_cn_id_filter=lop_cn_id)
    missing_count = grade_repository.count_missing_grade_rows_in_lhp(conn, lhp_id)
    return render_template(
        "admin/courses/detail.html",
        data=data,
        missing_count=missing_count,
        selected_lop_cn_id=lop_cn_id,
    )


@admin_bp.route("/lop-hoc-phan/<int:lhp_id>/lock", methods=["POST"])
@roles_required("ADMIN")
def lhp_lock(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        res = grade_service.lock_course(conn, actor, lhp_id)
        flash(
            f"Đã khóa bảng điểm vĩnh viễn ({res['zeroed_records']} kết quả thiếu điểm đã được gán 0).",
            "success",
        )
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.lhp_detail", lhp_id=lhp_id))


@admin_bp.route("/lop-hoc-phan/<int:lhp_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def lhp_delete(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        course_service.delete_course(conn, actor, lhp_id)
        flash("Đã xóa lớp học phần.", "success")
        return redirect(url_for("admin.lhp_list"))
    except AppError as exc:
        flash(exc.message, "error")
        return redirect(url_for("admin.lhp_detail", lhp_id=lhp_id))


@admin_bp.route("/lop-hoc-phan/<int:lhp_id>/retake", methods=["GET", "POST"])
@roles_required("ADMIN")
def lhp_retake(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    if request.method == "POST":
        ma_sv = request.form.get("ma_sv")
        try:
            enrollment_service.enroll_retake(conn, actor, lhp_id=lhp_id, ma_sv=ma_sv)
            flash(f"Đã ghi danh học lại học viên {(ma_sv or '').strip()} vào lớp học phần.", "success")
            return redirect(url_for("admin.lhp_detail", lhp_id=lhp_id))
        except AppError as exc:
            flash(exc.message, "error")
            data = enrollment_service.get_retake_candidates_page(
                conn, actor, lhp_id, search=(ma_sv or "").strip() or None
            )
            return render_template("admin/courses/retake.html", data=data), exc.status_code

    search = request.args.get("search", "").strip()
    data = enrollment_service.get_retake_candidates_page(
        conn, actor, lhp_id, search=search or None
    )
    return render_template("admin/courses/retake.html", data=data)


@admin_bp.route("/lop-hoc-phan/<int:lhp_id>/enrollments/<int:kq_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def lhp_delete_enrollment(lhp_id: int, kq_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        enrollment_service.delete_enrollment(conn, actor, lhp_id=lhp_id, ket_qua_id=kq_id)
        flash("Đã xóa bản ghi ghi danh.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.lhp_detail", lhp_id=lhp_id))
