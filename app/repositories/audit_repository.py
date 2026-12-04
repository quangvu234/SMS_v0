from __future__ import annotations

import sqlite3
from typing import Any


def insert_audit_log(
    conn: sqlite3.Connection,
    *,
    actor_account_id: int | None,
    actor_username_snapshot: str,
    actor_role_snapshot: str,
    actor_kind: str,
    action: str,
    target_type: str,
    target_id: str | None,
    target_code_snapshot: str | None,
    detail: str,
    created_at: str,
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO nhat_ky_he_thong (
            actor_account_id, actor_username_snapshot, actor_role_snapshot,
            actor_kind, action, target_type, target_id,
            target_code_snapshot, detail, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_account_id,
            actor_username_snapshot,
            actor_role_snapshot,
            actor_kind,
            action,
            target_type,
            target_id,
            target_code_snapshot,
            detail,
            created_at,
        ),
    )
    return int(cursor.lastrowid)


def list_audit_logs(
    conn: sqlite3.Connection,
    *,
    action: str | None = None,
    actor: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []
    if action:
        where.append("action = ?")
        params.append(action)
    if actor:
        where.append("actor_username_snapshot LIKE ?")
        params.append(f"%{actor}%")
    if date_from:
        where.append("created_at >= ?")
        params.append(date_from)
    if date_to:
        where.append("created_at <= ?")
        params.append(date_to)

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    total = int(
        conn.execute(
            f"SELECT COUNT(*) FROM nhat_ky_he_thong {where_sql}", params
        ).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT *
        FROM nhat_ky_he_thong
        {where_sql}
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def list_distinct_actions(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT action FROM nhat_ky_he_thong ORDER BY action"
    ).fetchall()
    return [r["action"] for r in rows]
