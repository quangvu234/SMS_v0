from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError
from app.repositories import account_repository
from app.security import Actor, hash_password
from app.services import audit_service
from app.time_utils import utc_now_iso


def _require_admin(actor: Actor) -> None:
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được quản lý tài khoản.")


def list_accounts(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    role: str | None = None,
    is_active_filter: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    _require_admin(actor)
    page = max(1, page)
    offset = (page - 1) * per_page

    is_active_val: int | None = None
    if is_active_filter == "1":
        is_active_val = 1
    elif is_active_filter == "0":
        is_active_val = 0

    clean_role = role if role in ("ADMIN", "LECTURER", "STUDENT") else None
    items, total = account_repository.list_accounts(
        conn,
        role=clean_role,
        is_active=is_active_val,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=offset,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    }


def set_account_active(
    conn: sqlite3.Connection,
    actor: Actor,
    account_id: int,
    *,
    active: bool,
) -> dict[str, Any]:
    """Khóa hoặc mở khóa quyền đăng nhập của tài khoản (độc lập trạng thái học tập, D18)."""
    _require_admin(actor)
    target = account_repository.get_by_id(conn, account_id)
    if not target:
        raise NotFoundError("Không tìm thấy tài khoản.")

    if target["role"] == "ADMIN" and not active:
        raise ConflictError("Không thể vô hiệu hóa tài khoản Quản trị viên duy nhất.")

    target_active = 1 if active else 0
    if int(target["is_active"]) == target_active:
        return target

    now_iso = utc_now_iso()
    with transaction(conn):
        account_repository.set_active_status(conn, account_id, target_active, now_iso)
        if active:
            account_repository.reset_login_failures(conn, account_id, now_iso)
        audit_service.record_event(
            conn,
            actor,
            action="MO_KHOA_TAI_KHOAN" if active else "KHOA_TAI_KHOAN",
            target_type="TAI_KHOAN",
            target_id=account_id,
            target_code=target["username"],
            detail=f"{'Mở khóa' if active else 'Vô hiệu hóa'} tài khoản {target['username']} ({target['role']}).",
        )

    updated = account_repository.get_by_id(conn, account_id)
    assert updated is not None
    updated.pop("password_hash", None)
    return updated


def reset_password_to_default(
    conn: sqlite3.Connection,
    actor: Actor,
    account_id: int,
) -> dict[str, Any]:
    """
    Đặt lại mật khẩu về mã định danh (username) cho Giảng viên / Học viên (D33, FR-04).
    Buộc đổi mật khẩu ở lần đăng nhập kế tiếp và thu hồi mọi phiên hiện có.
    """
    _require_admin(actor)
    target = account_repository.get_by_id(conn, account_id)
    if not target:
        raise NotFoundError("Không tìm thấy tài khoản.")

    if target["role"] == "ADMIN":
        raise ConflictError("Không sử dụng đặt lại về mã định danh cho tài khoản Quản trị viên.")

    new_hash = hash_password(target["username"])
    now_iso = utc_now_iso()
    with transaction(conn):
        account_repository.update_password(
            conn,
            account_id,
            new_hash,
            must_change_password=1,
            bump_session_version=True,
            now_iso=now_iso,
        )
        audit_service.record_event(
            conn,
            actor,
            action="DAT_LAI_MAT_KHAU",
            target_type="TAI_KHOAN",
            target_id=account_id,
            target_code=target["username"],
            detail=f"Đặt lại mật khẩu về mặc định cho tài khoản {target['username']} ({target['role']}).",
        )

    updated = account_repository.get_by_id(conn, account_id)
    assert updated is not None
    updated.pop("password_hash", None)
    return updated
