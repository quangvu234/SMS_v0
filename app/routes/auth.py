from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.errors import AppError
from app.security import (
    clear_session,
    current_actor,
    establish_session,
    login_required,
)
from app.services import auth_service

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    actor = current_actor()
    if actor is not None:
        if actor.must_change_password:
            return redirect(url_for("auth.change_password"))
        return redirect(url_for("main.index"))

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        conn = get_db()
        try:
            account = auth_service.authenticate(
                conn,
                username,
                password,
                max_attempts=current_app.config["MAX_FAILED_LOGIN_ATTEMPTS"],
                lock_minutes=current_app.config["LOGIN_LOCK_MINUTES"],
            )
        except AppError as exc:
            flash(exc.message, "error")
            return render_template("auth/login.html", username=username.strip()), exc.status_code

        establish_session(account)
        if account["must_change_password"]:
            flash("Vui lòng đổi mật khẩu lần đầu trước khi tiếp tục sử dụng hệ thống.", "info")
            return redirect(url_for("auth.change_password"))
        flash("Đăng nhập thành công.", "success")
        return redirect(url_for("main.index"))

    return render_template("auth/login.html", username="")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    clear_session()
    flash("Bạn đã đăng xuất khỏi hệ thống.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    actor = current_actor()
    assert actor is not None

    if request.method == "POST":
        conn = get_db()
        try:
            updated = auth_service.change_password(
                conn,
                actor,
                current_password=request.form.get("current_password"),
                new_password=request.form.get("new_password"),
                confirm_password=request.form.get("confirm_password"),
                min_length=current_app.config["MIN_PASSWORD_LENGTH"],
            )
        except AppError as exc:
            flash(exc.message, "error")
            return (
                render_template(
                    "auth/change_password.html",
                    forced=actor.must_change_password,
                ),
                exc.status_code,
            )

        establish_session(updated)
        flash("Đổi mật khẩu thành công.", "success")
        return redirect(url_for("main.index"))

    return render_template(
        "auth/change_password.html",
        forced=actor.must_change_password,
    )
