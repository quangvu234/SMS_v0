from __future__ import annotations

import sqlite3
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError


class AppError(Exception):
    """Lỗi nghiệp vụ hoặc phân quyền ở tầng service."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ValidationError(AppError):
    """Dữ liệu đầu vào không hợp lệ."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


class AuthenticationError(AppError):
    """Xác thực thất bại."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=401)


class AuthorizationError(AppError):
    """Không có quyền thực hiện thao tác."""

    def __init__(self, message: str = "Bạn không có quyền truy cập chức năng hoặc dữ liệu này.") -> None:
        super().__init__(message, status_code=403)


class NotFoundError(AppError):
    """Không tìm thấy bản ghi yêu cầu."""

    def __init__(self, message: str = "Không tìm thấy dữ liệu yêu cầu.") -> None:
        super().__init__(message, status_code=404)


class ConflictError(AppError):
    """Xung đột dữ liệu hoặc trạng thái nghiệp vụ."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=409)


def register_error_handlers(app: Flask) -> None:
    """Đăng ký trình xử lý lỗi HTTP và lỗi CSRF thân thiện tiếng Việt."""

    @app.errorhandler(AuthorizationError)
    def handle_authz_error(err: AuthorizationError):
        return render_template("errors/403.html", message=err.message), 403

    @app.errorhandler(NotFoundError)
    def handle_not_found_error(err: NotFoundError):
        return render_template("errors/404.html", message=err.message), 404

    @app.errorhandler(403)
    def handle_403(err):
        message = getattr(err, "description", None) or "Bạn không có quyền truy cập trang này."
        return render_template("errors/403.html", message=message), 403

    @app.errorhandler(404)
    def handle_404(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def handle_500(_err):
        return render_template("errors/500.html"), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_err):
        flash("Phiên biểu mẫu đã hết hạn hoặc không hợp lệ. Vui lòng thử lại.", "error")
        referrer = request.referrer
        if referrer:
            return redirect(referrer)
        return redirect(url_for("auth.login"))

    @app.errorhandler(sqlite3.IntegrityError)
    def handle_integrity_error(_err):
        app.logger.warning("SQLite IntegrityError encountered during request")
        return render_template(
            "errors/500.html",
            message="Dữ liệu vi phạm ràng buộc toàn vẹn. Vui lòng kiểm tra lại thao tác.",
        ), 409
