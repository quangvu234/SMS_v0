from __future__ import annotations

import sqlite3
from datetime import timedelta
from typing import Any

from app.db import transaction
from app.errors import AuthenticationError, ValidationError
from app.repositories import account_repository
from app.security import Actor, hash_password, verify_password
from app.time_utils import parse_utc_iso, utc_now, utc_now_iso


def authenticate(
    conn: sqlite3.Connection,
    username: str | None,
    password: str | None,
    *,
    max_attempts: int = 5,
    lock_minutes: int = 15,
) -> dict[str, Any]:
    """
    Xác thực người dùng theo FR-01 và FR-03:
    - Kiểm tra khóa tạm 15 phút sau 5 lần sai
    - Kiểm tra mật khẩu bcrypt
    - Kiểm tra trạng thái hoạt động (is_active)
    - Không ghi nhật ký đăng nhập (D42)
    """
    clean_username = (username or "").strip()
    raw_password = password or ""
    if not clean_username or not raw_password:
        raise ValidationError("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.")

    account = account_repository.get_by_username(conn, clean_username)
    if not account:
        raise AuthenticationError("Tên đăng nhập hoặc mật khẩu không đúng.")

    now = utc_now()
    locked_until_str = account.get("locked_until")
    if locked_until_str:
        locked_until = parse_utc_iso(locked_until_str)
        if now < locked_until:
            remaining_min = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            raise AuthenticationError(
                f"Tài khoản đang tạm khóa do đăng nhập sai nhiều lần. Vui lòng thử lại sau khoảng {remaining_min} phút."
            )

    if not verify_password(raw_password, account["password_hash"]):
        now_iso = utc_now_iso()
        prev_attempts = int(account["failed_attempts"])
        # Nếu hết thời gian khóa trước đó thì đếm lại từ 1
        if locked_until_str and now >= parse_utc_iso(locked_until_str):
            prev_attempts = 0
        new_attempts = prev_attempts + 1
        new_locked_until: str | None = None
        if new_attempts >= max_attempts:
            new_locked_until = (now + timedelta(minutes=lock_minutes)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
        with transaction(conn):
            account_repository.record_failed_login(
                conn, int(account["id"]), new_attempts, new_locked_until, now_iso
            )
        if new_locked_until is not None:
            raise AuthenticationError(
                f"Bạn đã nhập sai quá {max_attempts} lần. Tài khoản bị tạm khóa {lock_minutes} phút."
            )
        raise AuthenticationError("Tên đăng nhập hoặc mật khẩu không đúng.")

    if int(account["is_active"]) != 1:
        raise AuthenticationError(
            "Tài khoản đã bị vô hiệu hóa. Vui lòng liên hệ Quản trị viên."
        )

    if int(account["failed_attempts"]) > 0 or locked_until_str is not None:
        with transaction(conn):
            account_repository.reset_login_failures(
                conn, int(account["id"]), utc_now_iso()
            )

    refreshed = account_repository.get_by_id(conn, int(account["id"]))
    assert refreshed is not None
    refreshed.pop("password_hash", None)
    return refreshed


def change_password(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    current_password: str | None,
    new_password: str | None,
    confirm_password: str | None,
    min_length: int = 8,
) -> dict[str, Any]:
    """
    Đổi mật khẩu người dùng hiện tại (FR-02, BRL-24, A-02):
    - Kiểm tra mật khẩu hiện tại
    - Mật khẩu mới >= 8 ký tự, khác mật khẩu cũ, khác mã định danh (username)
    - Tắt cờ must_change_password và tăng session_version
    """
    if actor.account_id is None:
        raise AuthenticationError("Phiên đăng nhập không hợp lệ.")

    cur_pw = current_password or ""
    new_pw = new_password or ""
    cfm_pw = confirm_password or ""

    if not cur_pw or not new_pw or not cfm_pw:
        raise ValidationError("Vui lòng nhập đầy đủ các trường mật khẩu.")

    account = account_repository.get_by_id(conn, actor.account_id)
    if not account:
        raise AuthenticationError("Tài khoản không tồn tại.")

    if not verify_password(cur_pw, account["password_hash"]):
        raise ValidationError("Mật khẩu hiện tại không chính xác.")

    if len(new_pw) < min_length:
        raise ValidationError(f"Mật khẩu mới phải có ít nhất {min_length} ký tự.")

    if new_pw != cfm_pw:
        raise ValidationError("Xác nhận mật khẩu mới không khớp.")

    if new_pw == account["username"]:
        raise ValidationError("Mật khẩu mới không được trùng với tên đăng nhập / mã định danh.")

    if new_pw == cur_pw:
        raise ValidationError("Mật khẩu mới phải khác mật khẩu hiện tại.")

    pw_hash = hash_password(new_pw)
    now_iso = utc_now_iso()
    with transaction(conn):
        account_repository.update_password(
            conn,
            actor.account_id,
            pw_hash,
            must_change_password=0,
            bump_session_version=True,
            now_iso=now_iso,
        )

    updated = account_repository.get_by_id(conn, actor.account_id)
    assert updated is not None
    updated.pop("password_hash", None)
    return updated
