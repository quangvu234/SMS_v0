from __future__ import annotations

import sqlite3
from typing import Any

from app.errors import AuthorizationError
from app.repositories import audit_repository
from app.security import Actor
from app.time_utils import utc_now_iso


def record_event(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    action: str,
    target_type: str,
    target_id: int | str | None = None,
    target_code: str | None = None,
    detail: str,
) -> int:
    """Ghi một sự kiện nghiệp vụ vào nhat_ky_he_thong (phải nằm trong transaction của service)."""
    return audit_repository.insert_audit_log(
        conn,
        actor_account_id=actor.account_id,
        actor_username_snapshot=actor.username,
        actor_role_snapshot=actor.role,
        actor_kind=actor.kind,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        target_code_snapshot=target_code,
        detail=detail,
        created_at=utc_now_iso(),
    )


def list_logs(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    action: str | None = None,
    actor_filter: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    per_page: int = 25,
) -> dict[str, Any]:
    """Chỉ Admin được xem nhật ký hệ thống (FR-39)."""
    if actor.role != "ADMIN":
        raise AuthorizationError("Chỉ Quản trị viên mới được xem nhật ký hệ thống.")

    page = max(1, page)
    offset = (page - 1) * per_page
    items, total = audit_repository.list_audit_logs(
        conn,
        action=(action or "").strip() or None,
        actor=(actor_filter or "").strip() or None,
        date_from=(date_from or "").strip() or None,
        date_to=(date_to or "").strip() or None,
        limit=per_page,
        offset=offset,
    )
    actions = audit_repository.list_distinct_actions(conn)
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "actions": actions,
    }
