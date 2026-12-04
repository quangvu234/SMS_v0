from __future__ import annotations

from flask import current_app, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.errors import AppError
from app.repositories import catalog_repository
from app.routes.admin import admin_bp
from app.routes.helpers import get_page_arg, parse_optional_int, parse_required_int
from app.security import current_actor, roles_required
from app.services import catalog_service


# ======================== KHOA ========================
@admin_bp.route("/khoa")
@roles_required("ADMIN")
def khoa_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    search = request.args.get("search", "").strip()
    data = catalog_service.list_khoa(
        conn, actor, search=search or None, page=get_page_arg(), per_page=current_app.config["ITEMS_PER_PAGE"]
    )
    return render_template("admin/catalog/khoa_list.html", data=data, search=search)


@admin_bp.route("/khoa/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def khoa_create():
    actor = current_actor()
    assert actor is not None
    if request.method == "POST":
        conn = get_db()
        try:
            catalog_service.create_khoa(
                conn,
                actor,
                ma_khoa=request.form.get("ma_khoa"),
                ten_khoa=request.form.get("ten_khoa"),
            )
            flash("Đã thêm khoa mới.", "success")
            return redirect(url_for("admin.khoa_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template("admin/catalog/khoa_form.html", item=request.form, is_edit=False), exc.status_code
    return render_template("admin/catalog/khoa_form.html", item={}, is_edit=False)


@admin_bp.route("/khoa/<int:khoa_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def khoa_edit(khoa_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    item = catalog_repository.get_khoa_by_id(conn, khoa_id)
    if not item:
        flash("Không tìm thấy khoa.", "error")
        return redirect(url_for("admin.khoa_list"))

    if request.method == "POST":
        try:
            catalog_service.update_khoa(
                conn,
                actor,
                khoa_id,
                ma_khoa=request.form.get("ma_khoa"),
                ten_khoa=request.form.get("ten_khoa"),
            )
            flash("Đã cập nhật thông tin khoa.", "success")
            return redirect(url_for("admin.khoa_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template("admin/catalog/khoa_form.html", item=merged, is_edit=True), exc.status_code
    return render_template("admin/catalog/khoa_form.html", item=item, is_edit=True)


@admin_bp.route("/khoa/<int:khoa_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def khoa_delete(khoa_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        catalog_service.delete_khoa(conn, actor, khoa_id)
        flash("Đã xóa khoa.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.khoa_list"))


# ======================== CHUYÊN NGÀNH ========================
@admin_bp.route("/chuyen-nganh")
@roles_required("ADMIN")
def chuyen_nganh_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    search = request.args.get("search", "").strip()
    data = catalog_service.list_chuyen_nganh(
        conn,
        actor,
        khoa_id=khoa_id,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    khoas = catalog_repository.list_khoa(conn)
    return render_template(
        "admin/catalog/chuyen_nganh_list.html",
        data=data,
        khoas=khoas,
        filters={"khoa_id": khoa_id, "search": search},
    )


@admin_bp.route("/chuyen-nganh/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def chuyen_nganh_create():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoas = catalog_repository.list_khoa(conn)
    if request.method == "POST":
        try:
            khoa_id = parse_required_int(request.form.get("khoa_id"), "Khoa quản lý")
            catalog_service.create_chuyen_nganh(
                conn,
                actor,
                ma_cn=request.form.get("ma_cn"),
                ten_cn=request.form.get("ten_cn"),
                khoa_id=khoa_id,
            )
            flash("Đã thêm chuyên ngành mới.", "success")
            return redirect(url_for("admin.chuyen_nganh_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template(
                "admin/catalog/chuyen_nganh_form.html",
                item=request.form,
                khoas=khoas,
                is_edit=False,
            ), exc.status_code
    return render_template(
        "admin/catalog/chuyen_nganh_form.html", item={}, khoas=khoas, is_edit=False
    )


@admin_bp.route("/chuyen-nganh/<int:cn_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def chuyen_nganh_edit(cn_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    item = catalog_repository.get_chuyen_nganh_by_id(conn, cn_id)
    if not item:
        flash("Không tìm thấy chuyên ngành.", "error")
        return redirect(url_for("admin.chuyen_nganh_list"))
    khoas = catalog_repository.list_khoa(conn)

    if request.method == "POST":
        try:
            khoa_id = parse_required_int(request.form.get("khoa_id"), "Khoa quản lý")
            catalog_service.update_chuyen_nganh(
                conn,
                actor,
                cn_id,
                ma_cn=request.form.get("ma_cn"),
                ten_cn=request.form.get("ten_cn"),
                khoa_id=khoa_id,
            )
            flash("Đã cập nhật chuyên ngành.", "success")
            return redirect(url_for("admin.chuyen_nganh_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template(
                "admin/catalog/chuyen_nganh_form.html",
                item=merged,
                khoas=khoas,
                is_edit=True,
            ), exc.status_code
    return render_template(
        "admin/catalog/chuyen_nganh_form.html", item=item, khoas=khoas, is_edit=True
    )


@admin_bp.route("/chuyen-nganh/<int:cn_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def chuyen_nganh_delete(cn_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        catalog_service.delete_chuyen_nganh(conn, actor, cn_id)
        flash("Đã xóa chuyên ngành.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.chuyen_nganh_list"))


# ======================== KHÓA TUYỂN SINH ========================
@admin_bp.route("/khoa-tuyen-sinh")
@roles_required("ADMIN")
def khoa_ts_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    search = request.args.get("search", "").strip()
    data = catalog_service.list_khoa_tuyen_sinh(
        conn, actor, search=search or None, page=get_page_arg(), per_page=current_app.config["ITEMS_PER_PAGE"]
    )
    return render_template("admin/catalog/khoa_ts_list.html", data=data, search=search)


@admin_bp.route("/khoa-tuyen-sinh/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def khoa_ts_create():
    actor = current_actor()
    assert actor is not None
    if request.method == "POST":
        conn = get_db()
        try:
            nam = parse_required_int(request.form.get("nam_nhap_hoc"), "Năm nhập học")
            catalog_service.create_khoa_tuyen_sinh(
                conn,
                actor,
                ma_khoa_ts=request.form.get("ma_khoa_ts"),
                ten_khoa_ts=request.form.get("ten_khoa_ts"),
                nam_nhap_hoc=nam,
            )
            flash("Đã thêm khóa tuyển sinh mới.", "success")
            return redirect(url_for("admin.khoa_ts_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template("admin/catalog/khoa_ts_form.html", item=request.form, is_edit=False), exc.status_code
    return render_template("admin/catalog/khoa_ts_form.html", item={}, is_edit=False)


@admin_bp.route("/khoa-tuyen-sinh/<int:kts_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def khoa_ts_edit(kts_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    item = catalog_repository.get_khoa_ts_by_id(conn, kts_id)
    if not item:
        flash("Không tìm thấy khóa tuyển sinh.", "error")
        return redirect(url_for("admin.khoa_ts_list"))

    if request.method == "POST":
        try:
            nam = parse_required_int(request.form.get("nam_nhap_hoc"), "Năm nhập học")
            catalog_service.update_khoa_tuyen_sinh(
                conn,
                actor,
                kts_id,
                ma_khoa_ts=request.form.get("ma_khoa_ts"),
                ten_khoa_ts=request.form.get("ten_khoa_ts"),
                nam_nhap_hoc=nam,
            )
            flash("Đã cập nhật khóa tuyển sinh.", "success")
            return redirect(url_for("admin.khoa_ts_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template("admin/catalog/khoa_ts_form.html", item=merged, is_edit=True), exc.status_code
    return render_template("admin/catalog/khoa_ts_form.html", item=item, is_edit=True)


@admin_bp.route("/khoa-tuyen-sinh/<int:kts_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def khoa_ts_delete(kts_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        catalog_service.delete_khoa_tuyen_sinh(conn, actor, kts_id)
        flash("Đã xóa khóa tuyển sinh.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.khoa_ts_list"))


# ======================== LỚP CHUYÊN NGÀNH ========================
@admin_bp.route("/lop-chuyen-nganh")
@roles_required("ADMIN")
def lop_cn_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    khoa_ts_id = parse_optional_int(request.args.get("khoa_ts_id"))
    khoa_id = parse_optional_int(request.args.get("khoa_id"))
    search = request.args.get("search", "").strip()
    data = catalog_service.list_lop_chuyen_nganh(
        conn,
        actor,
        khoa_ts_id=khoa_ts_id,
        khoa_id=khoa_id,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    khoas = catalog_repository.list_khoa(conn)
    cohorts = catalog_repository.list_khoa_tuyen_sinh(conn)
    return render_template(
        "admin/catalog/lop_cn_list.html",
        data=data,
        khoas=khoas,
        cohorts=cohorts,
        filters={"khoa_ts_id": khoa_ts_id, "khoa_id": khoa_id, "search": search},
    )


@admin_bp.route("/lop-chuyen-nganh/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def lop_cn_create():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    majors = catalog_repository.list_chuyen_nganh(conn)
    cohorts = catalog_repository.list_khoa_tuyen_sinh(conn)
    if request.method == "POST":
        try:
            cn_id = parse_required_int(request.form.get("chuyen_nganh_id"), "Chuyên ngành")
            kts_id = parse_required_int(request.form.get("khoa_ts_id"), "Khóa tuyển sinh")
            catalog_service.create_lop_chuyen_nganh(
                conn,
                actor,
                ma_lop=request.form.get("ma_lop"),
                ten_lop=request.form.get("ten_lop"),
                chuyen_nganh_id=cn_id,
                khoa_ts_id=kts_id,
            )
            flash("Đã thêm lớp chuyên ngành mới.", "success")
            return redirect(url_for("admin.lop_cn_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template(
                "admin/catalog/lop_cn_form.html",
                item=request.form,
                majors=majors,
                cohorts=cohorts,
                is_edit=False,
            ), exc.status_code
    return render_template(
        "admin/catalog/lop_cn_form.html", item={}, majors=majors, cohorts=cohorts, is_edit=False
    )


@admin_bp.route("/lop-chuyen-nganh/<int:lop_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def lop_cn_edit(lop_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    item = catalog_repository.get_lop_cn_by_id(conn, lop_id)
    if not item:
        flash("Không tìm thấy lớp chuyên ngành.", "error")
        return redirect(url_for("admin.lop_cn_list"))
    majors = catalog_repository.list_chuyen_nganh(conn)
    cohorts = catalog_repository.list_khoa_tuyen_sinh(conn)

    if request.method == "POST":
        try:
            cn_id = parse_required_int(request.form.get("chuyen_nganh_id"), "Chuyên ngành")
            kts_id = parse_required_int(request.form.get("khoa_ts_id"), "Khóa tuyển sinh")
            catalog_service.update_lop_chuyen_nganh(
                conn,
                actor,
                lop_id,
                ma_lop=request.form.get("ma_lop"),
                ten_lop=request.form.get("ten_lop"),
                chuyen_nganh_id=cn_id,
                khoa_ts_id=kts_id,
            )
            flash("Đã cập nhật lớp chuyên ngành.", "success")
            return redirect(url_for("admin.lop_cn_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template(
                "admin/catalog/lop_cn_form.html",
                item=merged,
                majors=majors,
                cohorts=cohorts,
                is_edit=True,
            ), exc.status_code
    return render_template(
        "admin/catalog/lop_cn_form.html", item=item, majors=majors, cohorts=cohorts, is_edit=True
    )


@admin_bp.route("/lop-chuyen-nganh/<int:lop_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def lop_cn_delete(lop_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        catalog_service.delete_lop_chuyen_nganh(conn, actor, lop_id)
        flash("Đã xóa lớp chuyên ngành.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.lop_cn_list"))


# ======================== MÔN HỌC ========================
@admin_bp.route("/mon-hoc")
@roles_required("ADMIN")
def mon_hoc_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    search = request.args.get("search", "").strip()
    data = catalog_service.list_mon_hoc(
        conn, actor, search=search or None, page=get_page_arg(), per_page=current_app.config["ITEMS_PER_PAGE"]
    )
    return render_template("admin/catalog/mon_hoc_list.html", data=data, search=search)


@admin_bp.route("/mon-hoc/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def mon_hoc_create():
    actor = current_actor()
    assert actor is not None
    if request.method == "POST":
        conn = get_db()
        try:
            tc = parse_required_int(request.form.get("so_tin_chi"), "Số tín chỉ")
            catalog_service.create_mon_hoc(
                conn,
                actor,
                ma_mon=request.form.get("ma_mon"),
                ten_mon=request.form.get("ten_mon"),
                so_tin_chi=tc,
            )
            flash("Đã thêm môn học mới.", "success")
            return redirect(url_for("admin.mon_hoc_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template("admin/catalog/mon_hoc_form.html", item=request.form, is_edit=False), exc.status_code
    return render_template("admin/catalog/mon_hoc_form.html", item={}, is_edit=False)


@admin_bp.route("/mon-hoc/<int:mon_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def mon_hoc_edit(mon_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    item = catalog_repository.get_mon_hoc_by_id(conn, mon_id)
    if not item:
        flash("Không tìm thấy môn học.", "error")
        return redirect(url_for("admin.mon_hoc_list"))

    if request.method == "POST":
        try:
            tc = parse_required_int(request.form.get("so_tin_chi"), "Số tín chỉ")
            catalog_service.update_mon_hoc(
                conn,
                actor,
                mon_id,
                ma_mon=request.form.get("ma_mon"),
                ten_mon=request.form.get("ten_mon"),
                so_tin_chi=tc,
            )
            flash("Đã cập nhật môn học.", "success")
            return redirect(url_for("admin.mon_hoc_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template("admin/catalog/mon_hoc_form.html", item=merged, is_edit=True), exc.status_code
    return render_template("admin/catalog/mon_hoc_form.html", item=item, is_edit=True)


@admin_bp.route("/mon-hoc/<int:mon_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def mon_hoc_delete(mon_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        catalog_service.delete_mon_hoc(conn, actor, mon_id)
        flash("Đã xóa môn học.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.mon_hoc_list"))


# ======================== HỌC KỲ ========================
@admin_bp.route("/hoc-ky")
@roles_required("ADMIN")
def hoc_ky_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    search = request.args.get("search", "").strip()
    data = catalog_service.list_hoc_ky(
        conn, actor, search=search or None, page=get_page_arg(), per_page=current_app.config["ITEMS_PER_PAGE"]
    )
    return render_template("admin/catalog/hoc_ky_list.html", data=data, search=search)


@admin_bp.route("/hoc-ky/create", methods=["GET", "POST"])
@roles_required("ADMIN")
def hoc_ky_create():
    actor = current_actor()
    assert actor is not None
    if request.method == "POST":
        conn = get_db()
        try:
            nam = parse_required_int(request.form.get("nam_bat_dau"), "Năm bắt đầu năm học")
            ky = parse_required_int(request.form.get("so_hoc_ky"), "Số học kỳ")
            catalog_service.create_hoc_ky(
                conn,
                actor,
                nam_bat_dau=nam,
                so_hoc_ky=ky,
                ngay_bat_dau=request.form.get("ngay_bat_dau"),
                ngay_ket_thuc=request.form.get("ngay_ket_thuc"),
                han_khoa_diem_local=request.form.get("han_khoa_diem"),
                tz_name=current_app.config["APP_TIMEZONE"],
            )
            flash("Đã thêm học kỳ mới.", "success")
            return redirect(url_for("admin.hoc_ky_list"))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template("admin/catalog/hoc_ky_form.html", item=request.form, is_edit=False), exc.status_code
    return render_template("admin/catalog/hoc_ky_form.html", item={}, is_edit=False)


@admin_bp.route("/hoc-ky/<int:hk_id>/edit", methods=["GET", "POST"])
@roles_required("ADMIN")
def hoc_ky_edit(hk_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    item = catalog_repository.get_hoc_ky_by_id(conn, hk_id)
    if not item:
        flash("Không tìm thấy học kỳ.", "error")
        return redirect(url_for("admin.hoc_ky_list"))

    # Định dạng sẵn datetime-local theo giờ địa phương để hiển thị trên form
    from app.time_utils import get_tz, parse_utc_iso

    han_local = parse_utc_iso(item["han_khoa_diem"]).astimezone(
        get_tz(current_app.config["APP_TIMEZONE"])
    ).strftime("%Y-%m-%dT%H:%M")

    if request.method == "POST":
        try:
            nam = parse_required_int(request.form.get("nam_bat_dau"), "Năm bắt đầu năm học")
            ky = parse_required_int(request.form.get("so_hoc_ky"), "Số học kỳ")
            catalog_service.update_hoc_ky(
                conn,
                actor,
                hk_id,
                nam_bat_dau=nam,
                so_hoc_ky=ky,
                ngay_bat_dau=request.form.get("ngay_bat_dau"),
                ngay_ket_thuc=request.form.get("ngay_ket_thuc"),
                han_khoa_diem_local=request.form.get("han_khoa_diem"),
                tz_name=current_app.config["APP_TIMEZONE"],
            )
            flash("Đã cập nhật học kỳ.", "success")
            return redirect(url_for("admin.hoc_ky_list"))
        except AppError as exc:
            flash(exc.message, "error")
            merged = dict(item)
            merged.update(request.form)
            return render_template(
                "admin/catalog/hoc_ky_form.html",
                item=merged,
                han_local=request.form.get("han_khoa_diem", han_local),
                is_edit=True,
            ), exc.status_code

    return render_template(
        "admin/catalog/hoc_ky_form.html", item=item, han_local=han_local, is_edit=True
    )


@admin_bp.route("/hoc-ky/<int:hk_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def hoc_ky_delete(hk_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        catalog_service.delete_hoc_ky(conn, actor, hk_id)
        flash("Đã xóa học kỳ.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.hoc_ky_list"))
