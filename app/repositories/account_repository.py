from __future__ import annotations

import sqlite3
from typing import Any


def get_by_id(conn: sqlite3.Connection, account_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT tk.*,
               sv.ma_sv, sv.ho_ten AS sv_ho_ten, sv.trang_thai AS sv_trang_thai,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten
        FROM tai_khoan tk
        LEFT JOIN sinh_vien sv ON sv.id = tk.sinh_vien_id
        LEFT JOIN giang_vien gv ON gv.id = tk.giang_vien_id
        WHERE tk.id = ?
        """,
        (account_id,),
    ).fetchone()
    return dict(row) if row else None


def get_by_username(conn: sqlite3.Connection, username: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT tk.*,
               sv.ma_sv, sv.ho_ten AS sv_ho_ten,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten
        FROM tai_khoan tk
        LEFT JOIN sinh_vien sv ON sv.id = tk.sinh_vien_id
        LEFT JOIN giang_vien gv ON gv.id = tk.giang_vien_id
        WHERE tk.username = ?
        """,
        (username,),
    ).fetchone()
    return dict(row) if row else None


def get_admin(conn: sqlite3.Connection) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM tai_khoan WHERE role = 'ADMIN' LIMIT 1"
    ).fetchone()
    return dict(row) if row else None


def create_account(
    conn: sqlite3.Connection,
    *,
    username: str,
    password_hash: str,
    role: str,
    sinh_vien_id: int | None,
    giang_vien_id: int | None,
    is_active: int,
    must_change_password: int,
    now_iso: str,
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO tai_khoan (
            username, password_hash, role, sinh_vien_id, giang_vien_id,
            is_active, must_change_password, failed_attempts, locked_until,
            session_version, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL, 1, ?, ?)
        """,
        (
            username,
            password_hash,
            role,
            sinh_vien_id,
            giang_vien_id,
            is_active,
            must_change_password,
            now_iso,
            now_iso,
        ),
    )
    return int(cursor.lastrowid)


def record_failed_login(
    conn: sqlite3.Connection,
    account_id: int,
    failed_attempts: int,
    locked_until: str | None,
    now_iso: str,
) -> None:
    conn.execute(
        """
        UPDATE tai_khoan
        SET failed_attempts = ?, locked_until = ?, updated_at = ?
        WHERE id = ?
        """,
        (failed_attempts, locked_until, now_iso, account_id),
    )


def reset_login_failures(conn: sqlite3.Connection, account_id: int, now_iso: str) -> None:
    conn.execute(
        """
        UPDATE tai_khoan
        SET failed_attempts = 0, locked_until = NULL, updated_at = ?
        WHERE id = ?
        """,
        (now_iso, account_id),
    )


def update_password(
    conn: sqlite3.Connection,
    account_id: int,
    password_hash: str,
    must_change_password: int,
    bump_session_version: bool,
    now_iso: str,
) -> None:
    if bump_session_version:
        conn.execute(
            """
            UPDATE tai_khoan
            SET password_hash = ?,
                must_change_password = ?,
                failed_attempts = 0,
                locked_until = NULL,
                session_version = session_version + 1,
                updated_at = ?
            WHERE id = ?
            """,
            (password_hash, must_change_password, now_iso, account_id),
        )
    else:
        conn.execute(
            """
            UPDATE tai_khoan
            SET password_hash = ?,
                must_change_password = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (password_hash, must_change_password, now_iso, account_id),
        )


def set_active_status(
    conn: sqlite3.Connection, account_id: int, is_active: int, now_iso: str
) -> None:
    conn.execute(
        """
        UPDATE tai_khoan
        SET is_active = ?,
            session_version = CASE WHEN ? = 0 THEN session_version + 1 ELSE session_version END,
            updated_at = ?
        WHERE id = ?
        """,
        (is_active, is_active, now_iso, account_id),
    )


def delete_by_sinh_vien_id(conn: sqlite3.Connection, sinh_vien_id: int) -> None:
    conn.execute("DELETE FROM tai_khoan WHERE sinh_vien_id = ?", (sinh_vien_id,))


def delete_by_giang_vien_id(conn: sqlite3.Connection, giang_vien_id: int) -> None:
    conn.execute("DELETE FROM tai_khoan WHERE giang_vien_id = ?", (giang_vien_id,))


def list_accounts(
    conn: sqlite3.Connection,
    *,
    role: str | None = None,
    is_active: int | None = None,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []

    if role:
        where.append("tk.role = ?")
        params.append(role)
    if is_active is not None:
        where.append("tk.is_active = ?")
        params.append(is_active)
    if search:
        like = f"%{search}%"
        where.append("(tk.username LIKE ? OR sv.ho_ten LIKE ? OR gv.ho_ten LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    total = int(
        conn.execute(
            f"""
            SELECT COUNT(*)
            FROM tai_khoan tk
            LEFT JOIN sinh_vien sv ON sv.id = tk.sinh_vien_id
            LEFT JOIN giang_vien gv ON gv.id = tk.giang_vien_id
            {where_sql}
            """,
            params,
        ).fetchone()[0]
    )

    rows = conn.execute(
        f"""
        SELECT tk.id, tk.username, tk.role, tk.sinh_vien_id, tk.giang_vien_id,
               tk.is_active, tk.must_change_password, tk.failed_attempts, tk.locked_until,
               tk.created_at, tk.updated_at,
               COALESCE(sv.ho_ten, gv.ho_ten, 'Quản trị viên') AS display_name
        FROM tai_khoan tk
        LEFT JOIN sinh_vien sv ON sv.id = tk.sinh_vien_id
        LEFT JOIN giang_vien gv ON gv.id = tk.giang_vien_id
        {where_sql}
        ORDER BY CASE tk.role WHEN 'ADMIN' THEN 1 WHEN 'LECTURER' THEN 2 ELSE 3 END, tk.username
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total
