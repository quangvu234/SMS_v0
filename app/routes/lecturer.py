from __future__ import annotations

from flask import current_app, flash, redirect, render_template, request, url_for
from flask import Blueprint

from app.db import get_db
from app.errors import AppError
from app.repositories import catalog_repository, grade_request_repository
from app.routes.helpers import get_page_arg, parse_optional_int
from app.security import current_actor, roles_required
from app.services import course_service, grade_request_service, grade_service

lecturer_bp = Blueprint("lecturer", __name__)


@lecturer_bp.route("/courses")
@roles_required("LECTURER")
def courses_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    hoc_ky_id = parse_optional_int(request.args.get("hoc_ky_id"))
    trang_thai_diem = request.args.get("trang_thai_diem", "").strip()
    search = request.args.get("search", "").strip()

    data = course_service.list_courses(
        conn,
        actor,
        hoc_ky_id=hoc_ky_id,
        trang_thai_diem=trang_thai_diem or None,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "lecturer/courses_list.html",
        data=data,
        semesters=catalog_repository.list_hoc_ky(conn),
        filters={
            "hoc_ky_id": hoc_ky_id,
            "trang_thai_diem": trang_thai_diem,
            "search": search,
        },
    )


@lecturer_bp.route("/courses/<int:lhp_id>")
@roles_required("LECTURER")
def course_detail(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    lop_cn_id = parse_optional_int(request.args.get("lop_cn_id"))
    data = course_service.get_course_detail(conn, actor, lhp_id, lop_cn_id_filter=lop_cn_id)
    pending_map = grade_request_repository.list_pending_map_for_lhp(conn, lhp_id)
    return render_template(
        "lecturer/course_detail.html",
        data=data,
        pending_map=pending_map,
        selected_lop_cn_id=lop_cn_id,
    )


@lecturer_bp.route("/courses/<int:lhp_id>/grades", methods=["POST"])
@roles_required("LECTURER")
def save_grades(lhp_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()

    # Thu thập danh sách ket_qua_id gửi lên từ form
    entries: dict[int, dict[str, str | None]] = {}
    for raw_id in request.form.getlist("kq_ids"):
        try:
            kq_id = int(raw_id)
        except ValueError:
            flash("Mã kết quả học tập không hợp lệ.", "error")
            return redirect(url_for("lecturer.course_detail", lhp_id=lhp_id))
        entries[kq_id] = {
            "cc": request.form.get(f"cc_{kq_id}"),
            "gk": request.form.get(f"gk_{kq_id}"),
            "ck": request.form.get(f"ck_{kq_id}"),
        }

    try:
        res = grade_service.save_course_grades(conn, actor, lhp_id=lhp_id, entries=entries)
        if res["updated_count"] > 0:
            flash(f"Đã lưu điểm cho {res['updated_count']} học viên.", "success")
        else:
            flash("Không có thay đổi điểm nào được gửi.", "info")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("lecturer.course_detail", lhp_id=lhp_id))


@lecturer_bp.route("/grade-requests")
@roles_required("LECTURER")
def grade_requests_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    trang_thai = request.args.get("trang_thai", "").strip()
    search = request.args.get("search", "").strip()
    data = grade_request_service.list_requests(
        conn,
        actor,
        trang_thai=trang_thai or None,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "lecturer/grade_requests.html",
        data=data,
        filters={"trang_thai": trang_thai, "search": search},
    )


@lecturer_bp.route("/results/<int:ket_qua_id>/request-edit", methods=["GET", "POST"])
@roles_required("LECTURER")
def request_grade_edit(ket_qua_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    ctx = grade_request_service.get_request_submission_context(conn, actor, ket_qua_id)

    if request.method == "POST":
        try:
            req_id = grade_request_service.submit_request(
                conn,
                actor,
                ket_qua_id=ket_qua_id,
                raw_cc=request.form.get("new_cc"),
                raw_gk=request.form.get("new_gk"),
                raw_ck=request.form.get("new_ck"),
                ly_do=request.form.get("ly_do"),
            )
            flash(f"Đã gửi yêu cầu sửa điểm #{req_id} tới Quản trị viên.", "success")
            return redirect(url_for("lecturer.course_detail", lhp_id=ctx["kq"]["lop_hoc_phan_id"]))
        except AppError as exc:
            flash(exc.message, "error")
            return render_template(
                "lecturer/request_edit.html",
                kq=ctx["kq"],
                pending=ctx["pending"],
                form=request.form,
            ), exc.status_code

    return render_template(
        "lecturer/request_edit.html",
        kq=ctx["kq"],
        pending=ctx["pending"],
        form={},
    )
