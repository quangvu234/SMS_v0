from __future__ import annotations

import sqlite3
from typing import Any


def get_by_id(conn: sqlite3.Connection, lhp_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT lhp.*,
               mh.ma_mon, mh.ten_mon,
               hk.nam_bat_dau, hk.nam_hoc, hk.so_hoc_ky, hk.ten_hoc_ky,
               hk.ngay_bat_dau, hk.ngay_ket_thuc, hk.han_khoa_diem,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten,
               kts.ma_khoa_ts, kts.ten_khoa_ts, kts.nam_nhap_hoc
        FROM lop_hoc_phan lhp
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        JOIN giang_vien gv ON gv.id = lhp.giang_vien_id
        JOIN khoa_tuyen_sinh kts ON kts.id = lhp.khoa_ts_id
        WHERE lhp.id = ?
        """,
        (lhp_id,),
    ).fetchone()
    return dict(row) if row else None


def get_by_code(conn: sqlite3.Connection, ma_lhp: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM lop_hoc_phan WHERE ma_lhp = ?", (ma_lhp,)).fetchone()
    return dict(row) if row else None


def list_participating_classes(conn: sqlite3.Connection, lhp_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT l.*, cn.ma_cn, cn.ten_cn, k.ma_khoa, k.ten_khoa
        FROM lop_hp_lop_cn link
        JOIN lop_chuyen_nganh l ON l.id = link.lop_cn_id
        JOIN chuyen_nganh cn ON cn.id = l.chuyen_nganh_id
        JOIN khoa k ON k.id = cn.khoa_id
        WHERE link.lop_hoc_phan_id = ?
        ORDER BY l.ma_lop
        """,
        (lhp_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_lop_hoc_phan(
    conn: sqlite3.Connection,
    *,
    hoc_ky_id: int | None = None,
    mon_hoc_id: int | None = None,
    giang_vien_id: int | None = None,
    trang_thai_diem: str | None = None,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []
    if hoc_ky_id is not None:
        where.append("lhp.hoc_ky_id = ?")
        params.append(hoc_ky_id)
    if mon_hoc_id is not None:
        where.append("lhp.mon_hoc_id = ?")
        params.append(mon_hoc_id)
    if giang_vien_id is not None:
        where.append("lhp.giang_vien_id = ?")
        params.append(giang_vien_id)
    if trang_thai_diem in ("CHUA_KHOA", "DA_KHOA"):
        where.append("lhp.trang_thai_diem = ?")
        params.append(trang_thai_diem)
    if search:
        like = f"%{search}%"
        where.append("(lhp.ma_lhp LIKE ? OR mh.ma_mon LIKE ? OR mh.ten_mon LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    base_join = """
        FROM lop_hoc_phan lhp
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        JOIN giang_vien gv ON gv.id = lhp.giang_vien_id
        JOIN khoa_tuyen_sinh kts ON kts.id = lhp.khoa_ts_id
    """

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT lhp.*,
               mh.ma_mon, mh.ten_mon,
               hk.nam_hoc, hk.ten_hoc_ky, hk.han_khoa_diem,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten,
               kts.ma_khoa_ts, kts.nam_nhap_hoc,
               (SELECT GROUP_CONCAT(l.ma_lop, ', ')
                FROM lop_hp_lop_cn link
                JOIN lop_chuyen_nganh l ON l.id = link.lop_cn_id
                WHERE link.lop_hoc_phan_id = lhp.id) AS lop_tham_gia,
               (SELECT COUNT(*) FROM ket_qua_hoc_tap kq WHERE kq.lop_hoc_phan_id = lhp.id) AS si_so
        {base_join}
        {where_sql}
        ORDER BY hk.nam_bat_dau DESC, hk.so_hoc_ky DESC, lhp.ma_lhp
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def list_student_courses(
    conn: sqlite3.Connection,
    sinh_vien_id: int,
    *,
    hoc_ky_id: int | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where = ["kq.sinh_vien_id = ?"]
    params: list[Any] = [sinh_vien_id]
    if hoc_ky_id is not None:
        where.append("lhp.hoc_ky_id = ?")
        params.append(hoc_ky_id)
    where_sql = f"WHERE {' AND '.join(where)}"

    base_join = """
        FROM ket_qua_hoc_tap kq
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        JOIN giang_vien gv ON gv.id = lhp.giang_vien_id
    """

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT kq.id AS ket_qua_id, kq.nguon_ghi_danh,
               kq.diem_cc_10, kq.diem_gk_10, kq.diem_ck_10,
               kq.diem_tk_100, kq.dat, kq.xep_loai,
               lhp.id AS lop_hoc_phan_id, lhp.ma_lhp, lhp.so_tin_chi_snapshot,
               lhp.trang_thai_diem, lhp.ngay_khoa,
               mh.ma_mon, mh.ten_mon,
               hk.nam_hoc, hk.ten_hoc_ky, hk.ngay_bat_dau, hk.han_khoa_diem,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten
        {base_join}
        {where_sql}
        ORDER BY hk.ngay_bat_dau DESC, hk.nam_bat_dau DESC, hk.so_hoc_ky DESC, lhp.ma_lhp
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def create_lop_hoc_phan(
    conn: sqlite3.Connection,
    *,
    ma_lhp: str,
    mon_hoc_id: int,
    hoc_ky_id: int,
    giang_vien_id: int,
    khoa_ts_id: int,
    so_tin_chi_snapshot: int,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO lop_hoc_phan (
            ma_lhp, mon_hoc_id, hoc_ky_id, giang_vien_id, khoa_ts_id,
            so_tin_chi_snapshot, trang_thai_diem, ngay_khoa, nguon_khoa, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, 'CHUA_KHOA', NULL, NULL, ?)
        """,
        (
            ma_lhp,
            mon_hoc_id,
            hoc_ky_id,
            giang_vien_id,
            khoa_ts_id,
            so_tin_chi_snapshot,
            now_iso,
        ),
    )
    return int(cur.lastrowid)


def attach_lop_cn(
    conn: sqlite3.Connection, lop_hoc_phan_id: int, lop_cn_id: int
) -> None:
    conn.execute(
        "INSERT INTO lop_hp_lop_cn (lop_hoc_phan_id, lop_cn_id) VALUES (?, ?)",
        (lop_hoc_phan_id, lop_cn_id),
    )


def count_graded_or_requested_in_lhp(conn: sqlite3.Connection, lhp_id: int) -> int:
    graded = conn.execute(
        """
        SELECT COUNT(*) FROM ket_qua_hoc_tap
        WHERE lop_hoc_phan_id = ?
          AND (diem_cc_10 IS NOT NULL OR diem_gk_10 IS NOT NULL OR diem_ck_10 IS NOT NULL)
        """,
        (lhp_id,),
    ).fetchone()[0]
    hist = conn.execute(
        """
        SELECT COUNT(*) FROM lich_su_sua_diem lssd
        JOIN ket_qua_hoc_tap kq ON kq.id = lssd.ket_qua_id
        WHERE kq.lop_hoc_phan_id = ?
        """,
        (lhp_id,),
    ).fetchone()[0]
    reqs = conn.execute(
        """
        SELECT COUNT(*) FROM yeu_cau_sua_diem yc
        JOIN ket_qua_hoc_tap kq ON kq.id = yc.ket_qua_id
        WHERE kq.lop_hoc_phan_id = ?
        """,
        (lhp_id,),
    ).fetchone()[0]
    return int(graded) + int(hist) + int(reqs)


def delete_lop_hoc_phan(conn: sqlite3.Connection, lhp_id: int) -> None:
    conn.execute("DELETE FROM ket_qua_hoc_tap WHERE lop_hoc_phan_id = ?", (lhp_id,))
    conn.execute("DELETE FROM lop_hoc_phan WHERE id = ?", (lhp_id,))


def list_due_unlocked_lhp(conn: sqlite3.Connection, now_utc_iso: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT lhp.*, hk.han_khoa_diem
        FROM lop_hoc_phan lhp
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        WHERE lhp.trang_thai_diem = 'CHUA_KHOA'
          AND hk.han_khoa_diem <= ?
        ORDER BY hk.han_khoa_diem, lhp.id
        """,
        (now_utc_iso,),
    ).fetchall()
    return [dict(r) for r in rows]


def mark_locked(
    conn: sqlite3.Connection,
    lop_hoc_phan_id: int,
    *,
    ngay_khoa: str,
    nguon_khoa: str,
) -> int:
    cur = conn.execute(
        """
        UPDATE lop_hoc_phan
        SET trang_thai_diem = 'DA_KHOA', ngay_khoa = ?, nguon_khoa = ?
        WHERE id = ? AND trang_thai_diem = 'CHUA_KHOA'
        """,
        (ngay_khoa, nguon_khoa, lop_hoc_phan_id),
    )
    return cur.rowcount
