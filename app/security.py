from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from functools import wraps
from typing import Any, Callable

import bcrypt
from flask import current_app, flash, g, redirect, request, session, url_for
from flask_wtf.csrf import CSRFProtect

from app.db import get_db
from app.errors import AuthorizationError
from app.repositories import account_repository
from app.time_utils import parse_utc_iso, utc_now, utc_now_iso

csrf = CSRFProtect()

ROLE_LABELS = {
    "ADMIN": "Quản trị viên",
    "LECTURER": "Giảng viên",
    "STUDENT": "Học viên",
    "SYSTEM": "Hệ thống",
}


@dataclass(frozen=True)
class Actor:
    """Thông tin tác nhân đã xác thực tại server (không nhận từ client)."""

    account_id: int | None
    username: str
    role: str
    kind: str  # 'USER' hoặc 'SYSTEM'
    display_name: str
    sinh_vien_id: int | None = None
    giang_vien_id: int | None = None
    must_change_password: bool = False
    is_active: bool = True

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)


def system_actor() -> Actor:
    """Tác nhân kỹ thuật SYSTEM cho tác vụ khóa tự động (không phải tài khoản đăng nhập)."""
    return Actor(
        account_id=None,
        username="SYSTEM",
        role="SYSTEM",
        kind="SYSTEM",
        display_name="Hệ thống tự động",
    )


def hash_password(raw_password: str) -> str:
    """Băm mật khẩu bằng bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(raw_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(raw_password: str, password_hash: str) -> bool:
    """Kiểm tra mật khẩu thô với bcrypt hash."""
    if not raw_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(raw_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def establish_session(account: dict[str, Any]) -> None:
    """Thiết lập session sau khi đăng nhập thành công."""
    session.clear()
    session.permanent = True
    session["account_id"] = int(account["id"])
    session["session_version"] = int(account["session_version"])
    session["last_activity"] = utc_now_iso()


def clear_session() -> None:
    session.clear()


def register_security_hooks(app) -> None:
    """Đăng ký kiểm tra phiên, idle timeout 30 phút và ép buộc đổi mật khẩu trước mọi request."""

    @app.before_request
    def load_current_actor() -> Any:
        g.actor = None
        if request.endpoint == "static":
            return None

        account_id = session.get("account_id")
        if not account_id:
            return None

        last_activity_str = session.get("last_activity")
        if last_activity_str:
            try:
                last_activity = parse_utc_iso(last_activity_str)
                idle_limit = current_app.config.get(
                    "PERMANENT_SESSION_LIFETIME", timedelta(minutes=30)
                )
                if utc_now() - last_activity > idle_limit:
                    clear_session()
                    flash("Phiên làm việc đã hết hạn sau 30 phút không thao tác. Vui lòng đăng nhập lại.", "warning")
                    return redirect(url_for("auth.login"))
            except ValueError:
                clear_session()
                return redirect(url_for("auth.login"))

        conn = get_db()
        account = account_repository.get_by_id(conn, int(account_id))
        if (
            not account
            or int(account["is_active"]) != 1
            or int(account["session_version"]) != int(session.get("session_version", -1))
        ):
            clear_session()
            flash("Phiên đăng nhập không còn hiệu lực hoặc tài khoản đã bị vô hiệu hóa.", "warning")
            return redirect(url_for("auth.login"))

        display_name = (
            account.get("sv_ho_ten")
            or account.get("gv_ho_ten")
            or ("Quản trị viên" if account["role"] == "ADMIN" else account["username"])
        )
        actor = Actor(
            account_id=int(account["id"]),
            username=account["username"],
            role=account["role"],
            kind="USER",
            display_name=display_name,
            sinh_vien_id=account["sinh_vien_id"],
            giang_vien_id=account["giang_vien_id"],
            must_change_password=bool(account["must_change_password"]),
            is_active=bool(account["is_active"]),
        )
        g.actor = actor
        session["last_activity"] = utc_now_iso()

        if actor.must_change_password and request.endpoint not in (
            "auth.change_password",
            "auth.logout",
        ):
            flash("Bạn cần đổi mật khẩu mặc định hoặc sau khi được đặt lại trước khi sử dụng hệ thống.", "warning")
            return redirect(url_for("auth.change_password"))
        return None


def current_actor() -> Actor | None:
    return getattr(g, "actor", None)


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if current_actor() is None:
            flash("Vui lòng đăng nhập để tiếp tục.", "warning")
            return redirect(url_for("auth.login"))
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            actor = current_actor()
            if actor is None:
                flash("Vui lòng đăng nhập để tiếp tục.", "warning")
                return redirect(url_for("auth.login"))
            if actor.role not in allowed_roles:
                raise AuthorizationError("Bạn không có quyền truy cập chức năng này.")
            return fn(*args, **kwargs)

        return wrapper

    return decorator
