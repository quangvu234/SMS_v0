from __future__ import annotations

from flask import current_app, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.errors import AppError
from app.repositories import catalog_repository, profile_repository
from app.routes.admin import admin_bp
from app.routes.helpers import get_page_arg, parse_optional_int, parse_required_int
from app.security import current_actor, roles_required
from app.services import profile_service


# ======================== HỌC VIÊN ========================
@admin_bp.route("/sinh-vien")
@roles_required("ADMIN")
def sinh_vien_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    khoa_ts_id = parse_optional_int(request.args.get("khoa_ts_id"))
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    trang_thai = request.args.get("trang_thai", "").strip()
    search = request.args.get("search", "").strip()

    data = profile_service.list_students(
        conn,
        actor,
        khoa_id=khoa_id,
        khoa_ts_id=khoa_ts_id,
        lop_cn_id=lop_cn_id,
        trang_thai=trang_thai or None,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "admin/profiles/sinh_vien_list.html",
        data=data,
        khoas=catalog_repository.list_khoa(conn),
        cohorts=catalog_repository.list_khoa_tuyen_sinh(conn),
        classes=catalog_repository.list_lop_chuyen_nganh(conn),
        status_labels=profile_service.STUDENT_STATUS_LABELS,
        filters={
            "khoa_id": khoa_id,
            "khoa_ts_id": khoa_ts_id,
            "lop_cn_id": lop_cn_id,
            "trang_thai": trang_thai,
            "search": search,
        },
    )


@admin_bp.route("/sinh-vien/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def sinh_vien_create():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    classes = catalog_repository.list_lop_chuyen_nganh(conn)
    if request.method == "POST":
        try:
            lop_cn_id = parse_required_int(request.form.get("lop_cn_id"), "Lớp chuyên ngành")
            profile_service.create_student(
                conn,
                actor,
                ma_sv=request.form.get("ma_sv"),
                ho_ten=request.form.get("ho_ten"),
                ngay_sinh=request.form.get("ngay_sinh"),
                gioi_tinh=request.form.get("gioi_tinh"),
                email=request.form.get("email"),
                sdt=request.form.get("sdt"),
                que_quan=request.form.get("que_quan"),
                lop_cn_id=lop_cn_id,
                trang_thai=request.form.get("trang_thai", "DANG_HOC"),
                tz_name=current_app.config["APP_TIMEZONE"],
            )
            flash("Đã thêm hồ sơ học viên và tạo tài khoản mặc định.", "success")
            return redirect(url_for("admin.sinh_vien_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template(
                "admin/profiles/sinh_vien_form.html",
                item=request.form,
                classes=classes,
                status_labels=profile_service.STUDENT_STATUS_LABELS,
                is_edit=False,
            ), exc.status_code

    return render_template(
        "admin/profiles/sinh_vien_form.html",
        item={"trang_thai": "DANG_HOC"},
        classes=classes,
        status_labels=profile_service.STUDENT_STATUS_LABELS,
        is_edit=False,
    )


@admin_bp.route("/sinh-vien/<int:sv_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def sinh_vien_edit(sv_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        item = profile_service.get_student_detail(conn, actor, sv_id)
    except AppError as exc:
        flash(exc.message, "error")
        return redirect(url_for("admin.sinh_vien_list"))

    classes = catalog_repository.list_lop_chuyen_nganh(conn)
    has_enrollments = profile_repository.count_sinh_vien_enrollments(conn, sv_id) > 0

    if request.method == "POST":
        try:
            lop_cn_id = parse_required_int(request.form.get("lop_cn_id"), "Lớp chuyên ngành")
            profile_service.update_student(
                conn,
                actor,
                sv_id,
                ho_ten=request.form.get("ho_ten"),
                ngay_sinh=request.form.get("ngay_sinh"),
                gioi_tinh=request.form.get("gioi_tinh"),
                email=request.form.get("email"),
                sdt=request.form.get("sdt"),
                que_quan=request.form.get("que_quan"),
                lop_cn_id=lop_cn_id,
                trang_thai=request.form.get("trang_thai"),
                tz_name=current_app.config["APP_TIMEZONE"],
            )
            flash("Đã cập nhật hồ sơ học viên.", "success")
            return redirect(url_for("admin.sinh_vien_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template(
                "admin/profiles/sinh_vien_form.html",
                item=merged,
                classes=classes,
                status_labels=profile_service.STUDENT_STATUS_LABELS,
                has_enrollments=has_enrollments,
                is_edit=True,
            ), exc.status_code

    return render_template(
        "admin/profiles/sinh_vien_form.html",
        item=item,
        classes=classes,
        status_labels=profile_service.STUDENT_STATUS_LABELS,
        has_enrollments=has_enrollments,
        is_edit=True,
    )


@admin_bp.route("/sinh-vien/<int:sv_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def sinh_vien_delete(sv_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        profile_service.delete_student(conn, actor, sv_id)
        flash("Đã xóa hồ sơ học viên và tài khoản liên kết.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.sinh_vien_list"))


# ======================== GIẢNG VIÊN ========================
@admin_bp.route("/giang-vien")
@roles_required("ADMIN")
def giang_vien_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    search = request.args.get("search", "").strip()
    data = profile_service.list_lecturers(
        conn,
        actor,
        khoa_id=khoa_id,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "admin/profiles/giang_vien_list.html",
        data=data,
        khoas=catalog_repository.list_khoa(conn),
        filters={"khoa_id": khoa_id, "search": search},
    )


@admin_bp.route("/giang-vien/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def giang_vien_create():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoas = catalog_repository.list_khoa(conn)
    if request.method == "POST":
        try:
            khoa_id = parse_required_int(request.form.get("khoa_id"), "Khoa công tác")
            profile_service.create_lecturer(
                conn,
                actor,
                ma_gv=request.form.get("ma_gv"),
                ho_ten=request.form.get("ho_ten"),
                khoa_id=khoa_id,
                email=request.form.get("email"),
                sdt=request.form.get("sdt"),
                hoc_vi=request.form.get("hoc_vi"),
            )
            flash("Đã thêm hồ sơ giảng viên và tạo tài khoản mặc định.", "success")
            return redirect(url_for("admin.giang_vien_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template(
                "admin/profiles/giang_vien_form.html",
                item=request.form,
                khoas=khoas,
                is_edit=False,
            ), exc.status_code

    return render_template(
        "admin/profiles/giang_vien_form.html", item={}, khoas=khoas, is_edit=False
    )


@admin_bp.route("/giang-vien/<int:gv_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def giang_vien_edit(gv_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        item = profile_service.get_lecturer_detail(conn, actor, gv_id)
    except AppError as exc:
        flash(exc.message, "error")
        return redirect(url_for("admin.giang_vien_list"))

    khoas = catalog_repository.list_khoa(conn)
    if request.method == "POST":
        try:
            khoa_id = parse_required_int(request.form.get("khoa_id"), "Khoa công tác")
            profile_service.update_lecturer(
                conn,
                actor,
                gv_id,
                ho_ten=request.form.get("ho_ten"),
                khoa_id=khoa_id,
                email=request.form.get("email"),
                sdt=request.form.get("sdt"),
                hoc_vi=request.form.get("hoc_vi"),
            )
            flash("Đã cập nhật hồ sơ giảng viên.", "success")
            return redirect(url_for("admin.giang_vien_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template(
                "admin/profiles/giang_vien_form.html",
                item=merged,
                khoas=khoas,
                is_edit=True,
            ), exc.status_code

    return render_template(
        "admin/profiles/giang_vien_form.html", item=item, khoas=khoas, is_edit=True
    )


@admin_bp.route("/giang-vien/<int:gv_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def giang_vien_delete(gv_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        profile_service.delete_lecturer(conn, actor, gv_id)
        flash("Đã xóa hồ sơ giảng viên và tài khoản liên kết.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.giang_vien_list"))
