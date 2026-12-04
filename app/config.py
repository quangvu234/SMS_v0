from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    """Cấu hình mặc định cho ứng dụng Quản lý học viên."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-local-only-secret-key-change-me")
    DATABASE_PATH = os.getenv(
        "DATABASE_PATH", str(BASE_DIR / "instance" / "qlhv.db")
    )
    BACKUP_DIR = os.getenv(
        "BACKUP_DIR", str(BASE_DIR / "instance" / "backups")
    )
    SCHEMA_PATH = str(BASE_DIR / "database" / "schema.sql")

    APP_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Ho_Chi_Minh")
    AUTO_LOCK_POLL_SECONDS = int(os.getenv("AUTO_LOCK_POLL_SECONDS", "30"))

    DEMO_ADMIN_USERNAME = os.getenv("DEMO_ADMIN_USERNAME", "demo_admin")
    DEMO_ADMIN_PASSWORD = os.getenv("DEMO_ADMIN_PASSWORD", "")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    WTF_CSRF_TIME_LIMIT = 3600

    ITEMS_PER_PAGE = 20
    MAX_FAILED_LOGIN_ATTEMPTS = 5
    LOGIN_LOCK_MINUTES = 15
    MIN_PASSWORD_LENGTH = 8
