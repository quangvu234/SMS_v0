from __future__ import annotations

import sqlite3
from typing import Any


def count_pending_requests(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM yeu_cau_sua_diem WHERE trang_thai = 'CHO_DUYET'"
    ).fetchone()
    return int(row[0]) if row else 0


def get_pending_for_ket_qua(
    conn: sqlite3.Connection, ket_qua_id: int
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT * FROM yeu_cau_sua_diem
        WHERE ket_qua_id = ? AND trang_thai = 'CHO_DUYET'
        LIMIT 1
        """,
        (ket_qua_id,),
    ).fetchone()
    return dict(row) if row else None


def get_by_id(conn: sqlite3.Connection, request_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT yc.*,
               kq.lop_hoc_phan_id, kq.sinh_vien_id, kq.mon_hoc_id, kq.hoc_ky_id,
               kq.diem_cc_10, kq.diem_gk_10, kq.diem_ck_10, kq.diem_tk_100,
               sv.ma_sv, sv.ho_ten AS sv_ho_ten,
               l.ma_lop,
               lhp.ma_lhp, lhp.trang_thai_diem, lhp.giang_vien_id AS lhp_giang_vien_id,
               mh.ma_mon, mh.ten_mon,
               hk.nam_hoc, hk.ten_hoc_ky,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten,
               adm.username AS admin_username
        FROM yeu_cau_sua_diem yc
        JOIN ket_qua_hoc_tap kq ON kq.id = yc.ket_qua_id
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        JOIN giang_vien gv ON gv.id = yc.giang_vien_id
        LEFT JOIN tai_khoan adm ON adm.id = yc.admin_duyet_id
        WHERE yc.id = ?
        """,
        (request_id,),
    ).fetchone()
    return dict(row) if row else None


def create_request(
    conn: sqlite3.Connection,
    *,
    ket_qua_id: int,
    giang_vien_id: int,
    new_diem_cc_10: int | None,
    new_diem_gk_10: int | None,
    new_diem_ck_10: int | None,
    ly_do: str,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO yeu_cau_sua_diem (
            ket_qua_id, giang_vien_id, new_diem_cc_10, new_diem_gk_10, new_diem_ck_10,
            ly_do, trang_thai, ngay_tao
        )
        VALUES (?, ?, ?, ?, ?, ?, 'CHO_DUYET', ?)
        """,
        (
            ket_qua_id,
            giang_vien_id,
            new_diem_cc_10,
            new_diem_gk_10,
            new_diem_ck_10,
            ly_do,
            now_iso,
        ),
    )
    return int(cur.lastrowid)


def resolve_request(
    conn: sqlite3.Connection,
    request_id: int,
    *,
    trang_thai: str,
    admin_duyet_id: int,
    ghi_chu_duyet: str | None,
    ngay_duyet: str,
) -> int:
    cur = conn.execute(
        """
        UPDATE yeu_cau_sua_diem
        SET trang_thai = ?, admin_duyet_id = ?, ghi_chu_duyet = ?, ngay_duyet = ?
        WHERE id = ? AND trang_thai = 'CHO_DUYET'
        """,
        (trang_thai, admin_duyet_id, ghi_chu_duyet, ngay_duyet, request_id),
    )
    return cur.rowcount


def list_requests(
    conn: sqlite3.Connection,
    *,
    giang_vien_id: int | None = None,
    trang_thai: str | None = None,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []
    if giang_vien_id is not None:
        where.append("yc.giang_vien_id = ?")
        params.append(giang_vien_id)
    if trang_thai in ("CHO_DUYET", "DA_DUYET", "TU_CHOI"):
        where.append("yc.trang_thai = ?")
        params.append(trang_thai)
    if search:
        like = f"%{search}%"
        where.append("(sv.ma_sv LIKE ? OR sv.ho_ten LIKE ? OR lhp.ma_lhp LIKE ? OR gv.ma_gv LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    base_join = """
        FROM yeu_cau_sua_diem yc
        JOIN ket_qua_hoc_tap kq ON kq.id = yc.ket_qua_id
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        JOIN giang_vien gv ON gv.id = yc.giang_vien_id
        LEFT JOIN tai_khoan adm ON adm.id = yc.admin_duyet_id
    """

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT yc.*,
               kq.diem_cc_10, kq.diem_gk_10, kq.diem_ck_10, kq.diem_tk_100,
               sv.ma_sv, sv.ho_ten AS sv_ho_ten,
               lhp.id AS lop_hoc_phan_id, lhp.ma_lhp,
               mh.ma_mon, mh.ten_mon,
               hk.nam_hoc, hk.ten_hoc_ky,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten,
               adm.username AS admin_username
        {base_join}
        {where_sql}
        ORDER BY CASE yc.trang_thai WHEN 'CHO_DUYET' THEN 0 ELSE 1 END, yc.ngay_tao DESC, yc.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def list_pending_map_for_lhp(
    conn: sqlite3.Connection, lhp_id: int
) -> dict[int, dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT yc.*
        FROM yeu_cau_sua_diem yc
        JOIN ket_qua_hoc_tap kq ON kq.id = yc.ket_qua_id
        WHERE kq.lop_hoc_phan_id = ? AND yc.trang_thai = 'CHO_DUYET'
        """,
        (lhp_id,),
    ).fetchall()
    return {int(r["ket_qua_id"]): dict(r) for r in rows}
