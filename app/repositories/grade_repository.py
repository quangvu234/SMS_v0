from __future__ import annotations

import sqlite3
from typing import Any


def update_scores(
    conn: sqlite3.Connection,
    ket_qua_id: int,
    *,
    diem_cc_10: int | None,
    diem_gk_10: int | None,
    diem_ck_10: int | None,
    now_iso: str,
) -> None:
    conn.execute(
        """
        UPDATE ket_qua_hoc_tap
        SET diem_cc_10 = ?, diem_gk_10 = ?, diem_ck_10 = ?, updated_at = ?
        WHERE id = ?
        """,
        (diem_cc_10, diem_gk_10, diem_ck_10, now_iso, ket_qua_id),
    )


def insert_grade_history(
    conn: sqlite3.Connection,
    *,
    ket_qua_id: int,
    yeu_cau_id: int | None,
    actor_account_id: int | None,
    actor_username_snapshot: str,
    actor_kind: str,
    old_diem_cc_10: int | None,
    old_diem_gk_10: int | None,
    old_diem_ck_10: int | None,
    new_diem_cc_10: int | None,
    new_diem_gk_10: int | None,
    new_diem_ck_10: int | None,
    nguon_thay_doi: str,
    ghi_chu: str | None,
    created_at: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO lich_su_sua_diem (
            ket_qua_id, yeu_cau_id, actor_account_id, actor_username_snapshot,
            actor_kind, old_diem_cc_10, old_diem_gk_10, old_diem_ck_10,
            new_diem_cc_10, new_diem_gk_10, new_diem_ck_10,
            nguon_thay_doi, ghi_chu, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ket_qua_id,
            yeu_cau_id,
            actor_account_id,
            actor_username_snapshot,
            actor_kind,
            old_diem_cc_10,
            old_diem_gk_10,
            old_diem_ck_10,
            new_diem_cc_10,
            new_diem_gk_10,
            new_diem_ck_10,
            nguon_thay_doi,
            ghi_chu,
            created_at,
        ),
    )
    return int(cur.lastrowid)


def list_missing_grade_rows_in_lhp(
    conn: sqlite3.Connection, lop_hoc_phan_id: int
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT *
        FROM ket_qua_hoc_tap
        WHERE lop_hoc_phan_id = ?
          AND (diem_cc_10 IS NULL OR diem_gk_10 IS NULL OR diem_ck_10 IS NULL)
        """,
        (lop_hoc_phan_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def count_missing_grade_rows_in_lhp(
    conn: sqlite3.Connection, lop_hoc_phan_id: int
) -> int:
    return int(
        conn.execute(
            """
            SELECT COUNT(*)
            FROM ket_qua_hoc_tap
            WHERE lop_hoc_phan_id = ?
              AND (diem_cc_10 IS NULL OR diem_gk_10 IS NULL OR diem_ck_10 IS NULL)
            """,
            (lop_hoc_phan_id,),
        ).fetchone()[0]
    )


def count_other_retake_enrollments(
    conn: sqlite3.Connection,
    *,
    sinh_vien_id: int,
    mon_hoc_id: int,
    exclude_ket_qua_id: int,
) -> int:
    return int(
        conn.execute(
            """
            SELECT COUNT(*)
            FROM ket_qua_hoc_tap
            WHERE sinh_vien_id = ?
              AND mon_hoc_id = ?
              AND id != ?
              AND nguon_ghi_danh = 'RETAKE'
            """,
            (sinh_vien_id, mon_hoc_id, exclude_ket_qua_id),
        ).fetchone()[0]
    )


def list_grade_history(
    conn: sqlite3.Connection,
    *,
    nguon_thay_doi: str | None = None,
    search: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []
    if nguon_thay_doi:
        where.append("ls.nguon_thay_doi = ?")
        params.append(nguon_thay_doi)
    if search:
        like = f"%{search}%"
        where.append(
            "(sv.ma_sv LIKE ? OR sv.ho_ten LIKE ? OR lhp.ma_lhp LIKE ? OR ls.actor_username_snapshot LIKE ?)"
        )
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    base_join = """
        FROM lich_su_sua_diem ls
        JOIN ket_qua_hoc_tap kq ON kq.id = ls.ket_qua_id
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
    """

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT ls.*,
               sv.ma_sv, sv.ho_ten AS sv_ho_ten,
               lhp.ma_lhp, mh.ma_mon, mh.ten_mon
        {base_join}
        {where_sql}
        ORDER BY ls.created_at DESC, ls.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total
