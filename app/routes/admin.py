from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.errors import AppError
from app.routes.helpers import get_page_arg
from app.security import current_actor, roles_required
from app.services import account_service, audit_service, grade_request_service, grade_service

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/accounts")
@roles_required("ADMIN")
def accounts_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    role = request.args.get("role", "").strip()
    is_active = request.args.get("is_active", "").strip()
    search = request.args.get("search", "").strip()
    page = get_page_arg()

    data = account_service.list_accounts(
        conn,
        actor,
        role=role or None,
        is_active_filter=is_active or None,
        search=search or None,
        page=page,
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "admin/accounts/list.html",
        data=data,
        filters={"role": role, "is_active": is_active, "search": search},
    )


@admin_bp.route("/accounts/<int:account_id>/activate", methods=["POST"])
@roles_required("ADMIN")
def account_activate(account_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        acc = account_service.set_account_active(conn, actor, account_id, active=True)
        flash(f"Đã mở khóa tài khoản {acc['username']}.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.accounts_list"))


@admin_bp.route("/accounts/<int:account_id>/deactivate", methods=["POST"])
@roles_required("ADMIN")
def account_deactivate(account_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        acc = account_service.set_account_active(conn, actor, account_id, active=False)
        flash(f"Đã vô hiệu hóa tài khoản {acc['username']}.", "success")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.accounts_list"))


@admin_bp.route("/accounts/<int:account_id>/reset-password", methods=["POST"])
@roles_required("ADMIN")
def account_reset_password(account_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        acc = account_service.reset_password_to_default(conn, actor, account_id)
        flash(
            f"Đã đặt lại mật khẩu tài khoản {acc['username']} về mặc định (buộc đổi ở lần đăng nhập kế tiếp).",
            "success",
        )
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.accounts_list"))


@admin_bp.route("/audit-logs")
@roles_required("ADMIN")
def audit_logs():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    action = request.args.get("action", "").strip()
    actor_filter = request.args.get("actor", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    page = get_page_arg()

    data = audit_service.list_logs(
        conn,
        actor,
        action=action or None,
        actor_filter=actor_filter or None,
        date_from=date_from or None,
        date_to=(date_to + "T23:59:59Z") if date_to and len(date_to) == 10 else (date_to or None),
        page=page,
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "admin/audit_logs.html",
        data=data,
        filters={
            "action": action,
            "actor": actor_filter,
            "date_from": date_from,
            "date_to": date_to,
        },
    )


@admin_bp.route("/grade-requests")
@roles_required("ADMIN")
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
        "admin/grade_requests.html",
        data=data,
        filters={"trang_thai": trang_thai, "search": search},
    )


@admin_bp.route("/grade-requests/<int:req_id>/approve", methods=["POST"])
@roles_required("ADMIN")
def grade_request_approve(req_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        res = grade_request_service.approve_request(
            conn, actor, req_id, ghi_chu=request.form.get("ghi_chu")
        )
        flash(f"Đã duyệt yêu cầu sửa điểm #{req_id} và cập nhật điểm mới.", "success")
        if res.get("retake_warning"):
            flash(
                "Cảnh báo (A-03): Điểm cũ chuyển sang Đạt trong khi học viên đã ghi danh học lại. "
                "Hệ thống giữ nguyên lịch sử học lại để Quản trị viên xem xét.",
                "warning",
            )
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.grade_requests_list"))


@admin_bp.route("/grade-requests/<int:req_id>/reject", methods=["POST"])
@roles_required("ADMIN")
def grade_request_reject(req_id: int):
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    try:
        grade_request_service.reject_request(
            conn, actor, req_id, ly_do_tu_choi=request.form.get("ly_do_tu_choi")
        )
        flash(f"Đã từ chối yêu cầu sửa điểm #{req_id} (điểm được giữ nguyên).", "info")
    except AppError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.grade_requests_list"))


@admin_bp.route("/grade-history")
@roles_required("ADMIN")
def grade_history():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    nguon_thay_doi = request.args.get("nguon_thay_doi", "").strip()
    search = request.args.get("search", "").strip()
    data = grade_service.list_grade_history(
        conn,
        actor,
        nguon_thay_doi=nguon_thay_doi or None,
        search=search or None,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "admin/grade_history.html",
        data=data,
        filters={"nguon_thay_doi": nguon_thay_doi, "search": search},
    )


# Đăng ký các nhóm tuyến đường con trên cùng blueprint admin_bp
from app.routes import admin_catalog, admin_courses, admin_profiles  # noqa: E402, F401
