from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from flask import Flask

from app.cli import register_cli
from app.config import Config
from app.db import init_app_db
from app.errors import register_error_handlers
from app.routes import register_blueprints
from app.security import ROLE_LABELS, csrf, current_actor, register_security_hooks
from app.time_utils import format_date_vn, format_utc_to_local
from app.validators import format_grade_10, format_tk_100, xep_loai_label


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Application Factory khởi tạo ứng dụng Flask Quản lý học viên."""
    load_dotenv()

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Bảo đảm biến DEBUG tắt mặc định nếu không cấu hình rõ
    app.config.setdefault("DEBUG", False)

    csrf.init_app(app)
    init_app_db(app)
    register_security_hooks(app)
    register_error_handlers(app)
    register_blueprints(app)
    register_cli(app)

    @app.context_processor
    def inject_template_helpers() -> dict[str, Any]:
        return {
            "current_actor": current_actor(),
            "role_labels": ROLE_LABELS,
            "format_grade_10": format_grade_10,
            "format_tk_100": format_tk_100,
            "xep_loai_label": xep_loai_label,
            "format_date_vn": format_date_vn,
            "format_utc_to_local": lambda ts: format_utc_to_local(
                ts, app.config.get("APP_TIMEZONE", "Asia/Ho_Chi_Minh")
            ),
        }

    return app
