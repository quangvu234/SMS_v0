from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Đăng ký các blueprint tuyến đường theo phân hệ."""
    from app.routes.admin import admin_bp
    from app.routes.auth import auth_bp
    from app.routes.lecturer import lecturer_bp
    from app.routes.main import main_bp
    from app.routes.reports import reports_bp
    from app.routes.student import student_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(lecturer_bp, url_prefix="/lecturer")
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(reports_bp, url_prefix="/reports")
