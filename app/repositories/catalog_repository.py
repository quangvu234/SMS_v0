from __future__ import annotations

import sqlite3
from typing import Any


# --- Khoa ---
def list_khoa(
    conn: sqlite3.Connection,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where_sql = ""
    params: list[Any] = []
    if search:
        like = f"%{search}%"
        where_sql = "WHERE ma_khoa LIKE ? OR ten_khoa LIKE ?"
        params.extend([like, like])

    if limit is None:
        rows = conn.execute(
            f"SELECT * FROM khoa {where_sql} ORDER BY ma_khoa", params
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(f"SELECT COUNT(*) FROM khoa {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"SELECT * FROM khoa {where_sql} ORDER BY ma_khoa LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_khoa_by_id(conn: sqlite3.Connection, khoa_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM khoa WHERE id = ?", (khoa_id,)).fetchone()
    return dict(row) if row else None


def get_khoa_by_code(conn: sqlite3.Connection, ma_khoa: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM khoa WHERE ma_khoa = ?", (ma_khoa,)).fetchone()
    return dict(row) if row else None


def create_khoa(conn: sqlite3.Connection, ma_khoa: str, ten_khoa: str, now_iso: str) -> int:
    cur = conn.execute(
        "INSERT INTO khoa (ma_khoa, ten_khoa, created_at) VALUES (?, ?, ?)",
        (ma_khoa, ten_khoa, now_iso),
    )
    return int(cur.lastrowid)


def update_khoa(conn: sqlite3.Connection, khoa_id: int, ma_khoa: str, ten_khoa: str) -> None:
    conn.execute(
        "UPDATE khoa SET ma_khoa = ?, ten_khoa = ? WHERE id = ?",
        (ma_khoa, ten_khoa, khoa_id),
    )


def count_khoa_references(conn: sqlite3.Connection, khoa_id: int) -> int:
    cn_cnt = conn.execute(
        "SELECT COUNT(*) FROM chuyen_nganh WHERE khoa_id = ?", (khoa_id,)
    ).fetchone()[0]
    gv_cnt = conn.execute(
        "SELECT COUNT(*) FROM giang_vien WHERE khoa_id = ?", (khoa_id,)
    ).fetchone()[0]
    return int(cn_cnt) + int(gv_cnt)


def delete_khoa(conn: sqlite3.Connection, khoa_id: int) -> None:
    conn.execute("DELETE FROM khoa WHERE id = ?", (khoa_id,))


# --- Chuyên ngành ---
def list_chuyen_nganh(
    conn: sqlite3.Connection,
    khoa_id: int | None = None,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if khoa_id is not None:
        where.append("cn.khoa_id = ?")
        params.append(khoa_id)
    if search:
        like = f"%{search}%"
        where.append("(cn.ma_cn LIKE ? OR cn.ten_cn LIKE ?)")
        params.extend([like, like])
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    if limit is None:
        rows = conn.execute(
            f"""
            SELECT cn.*, k.ma_khoa, k.ten_khoa
            FROM chuyen_nganh cn
            JOIN khoa k ON k.id = cn.khoa_id
            {where_sql}
            ORDER BY k.ma_khoa, cn.ma_cn
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(
            f"SELECT COUNT(*) FROM chuyen_nganh cn {where_sql}", params
        ).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT cn.*, k.ma_khoa, k.ten_khoa
        FROM chuyen_nganh cn
        JOIN khoa k ON k.id = cn.khoa_id
        {where_sql}
        ORDER BY k.ma_khoa, cn.ma_cn
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_chuyen_nganh_by_id(conn: sqlite3.Connection, cn_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT cn.*, k.ma_khoa, k.ten_khoa
        FROM chuyen_nganh cn
        JOIN khoa k ON k.id = cn.khoa_id
        WHERE cn.id = ?
        """,
        (cn_id,),
    ).fetchone()
    return dict(row) if row else None


def get_chuyen_nganh_by_code(conn: sqlite3.Connection, ma_cn: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM chuyen_nganh WHERE ma_cn = ?", (ma_cn,)).fetchone()
    return dict(row) if row else None


def create_chuyen_nganh(
    conn: sqlite3.Connection, ma_cn: str, ten_cn: str, khoa_id: int, now_iso: str
) -> int:
    cur = conn.execute(
        "INSERT INTO chuyen_nganh (ma_cn, ten_cn, khoa_id, created_at) VALUES (?, ?, ?, ?)",
        (ma_cn, ten_cn, khoa_id, now_iso),
    )
    return int(cur.lastrowid)


def update_chuyen_nganh(
    conn: sqlite3.Connection, cn_id: int, ma_cn: str, ten_cn: str, khoa_id: int
) -> None:
    conn.execute(
        "UPDATE chuyen_nganh SET ma_cn = ?, ten_cn = ?, khoa_id = ? WHERE id = ?",
        (ma_cn, ten_cn, khoa_id, cn_id),
    )


def count_chuyen_nganh_references(conn: sqlite3.Connection, cn_id: int) -> int:
    cnt = conn.execute(
        "SELECT COUNT(*) FROM lop_chuyen_nganh WHERE chuyen_nganh_id = ?", (cn_id,)
    ).fetchone()[0]
    return int(cnt)


def delete_chuyen_nganh(conn: sqlite3.Connection, cn_id: int) -> None:
    conn.execute("DELETE FROM chuyen_nganh WHERE id = ?", (cn_id,))


# --- Khóa tuyển sinh ---
def list_khoa_tuyen_sinh(
    conn: sqlite3.Connection,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where_sql = ""
    params: list[Any] = []
    if search:
        like = f"%{search}%"
        where_sql = "WHERE ma_khoa_ts LIKE ? OR ten_khoa_ts LIKE ?"
        params.extend([like, like])

    if limit is None:
        rows = conn.execute(
            f"SELECT * FROM khoa_tuyen_sinh {where_sql} ORDER BY nam_nhap_hoc DESC, ma_khoa_ts",
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(
            f"SELECT COUNT(*) FROM khoa_tuyen_sinh {where_sql}", params
        ).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT * FROM khoa_tuyen_sinh {where_sql}
        ORDER BY nam_nhap_hoc DESC, ma_khoa_ts
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_khoa_ts_by_id(conn: sqlite3.Connection, kts_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM khoa_tuyen_sinh WHERE id = ?", (kts_id,)).fetchone()
    return dict(row) if row else None


def get_khoa_ts_by_code(conn: sqlite3.Connection, ma_khoa_ts: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM khoa_tuyen_sinh WHERE ma_khoa_ts = ?", (ma_khoa_ts,)
    ).fetchone()
    return dict(row) if row else None


def create_khoa_tuyen_sinh(
    conn: sqlite3.Connection,
    ma_khoa_ts: str,
    ten_khoa_ts: str,
    nam_nhap_hoc: int,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO khoa_tuyen_sinh (ma_khoa_ts, ten_khoa_ts, nam_nhap_hoc, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (ma_khoa_ts, ten_khoa_ts, nam_nhap_hoc, now_iso),
    )
    return int(cur.lastrowid)


def update_khoa_tuyen_sinh(
    conn: sqlite3.Connection,
    kts_id: int,
    ma_khoa_ts: str,
    ten_khoa_ts: str,
    nam_nhap_hoc: int,
) -> None:
    conn.execute(
        """
        UPDATE khoa_tuyen_sinh
        SET ma_khoa_ts = ?, ten_khoa_ts = ?, nam_nhap_hoc = ?
        WHERE id = ?
        """,
        (ma_khoa_ts, ten_khoa_ts, nam_nhap_hoc, kts_id),
    )


def count_khoa_ts_references(conn: sqlite3.Connection, kts_id: int) -> int:
    lop_cnt = conn.execute(
        "SELECT COUNT(*) FROM lop_chuyen_nganh WHERE khoa_ts_id = ?", (kts_id,)
    ).fetchone()[0]
    lhp_cnt = conn.execute(
        "SELECT COUNT(*) FROM lop_hoc_phan WHERE khoa_ts_id = ?", (kts_id,)
    ).fetchone()[0]
    return int(lop_cnt) + int(lhp_cnt)


def delete_khoa_tuyen_sinh(conn: sqlite3.Connection, kts_id: int) -> None:
    conn.execute("DELETE FROM khoa_tuyen_sinh WHERE id = ?", (kts_id,))


# --- Lớp chuyên ngành ---
def list_lop_chuyen_nganh(
    conn: sqlite3.Connection,
    khoa_ts_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_id: int | None = None,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if khoa_ts_id is not None:
        where.append("l.khoa_ts_id = ?")
        params.append(khoa_ts_id)
    if chuyen_nganh_id is not None:
        where.append("l.chuyen_nganh_id = ?")
        params.append(chuyen_nganh_id)
    if khoa_id is not None:
        where.append("cn.khoa_id = ?")
        params.append(khoa_id)
    if search:
        like = f"%{search}%"
        where.append("(l.ma_lop LIKE ? OR l.ten_lop LIKE ?)")
        params.extend([like, like])
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    base_join = """
        FROM lop_chuyen_nganh l
        JOIN chuyen_nganh cn ON cn.id = l.chuyen_nganh_id
        JOIN khoa k ON k.id = cn.khoa_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
    """

    if limit is None:
        rows = conn.execute(
            f"""
            SELECT l.*, cn.ma_cn, cn.ten_cn, k.id AS khoa_id, k.ma_khoa, k.ten_khoa,
                   kts.ma_khoa_ts, kts.ten_khoa_ts, kts.nam_nhap_hoc
            {base_join}
            {where_sql}
            ORDER BY kts.nam_nhap_hoc DESC, l.ma_lop
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT l.*, cn.ma_cn, cn.ten_cn, k.id AS khoa_id, k.ma_khoa, k.ten_khoa,
               kts.ma_khoa_ts, kts.ten_khoa_ts, kts.nam_nhap_hoc
        {base_join}
        {where_sql}
        ORDER BY kts.nam_nhap_hoc DESC, l.ma_lop
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_lop_cn_by_id(conn: sqlite3.Connection, lop_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT l.*, cn.ma_cn, cn.ten_cn, k.id AS khoa_id, k.ma_khoa, k.ten_khoa,
               kts.ma_khoa_ts, kts.ten_khoa_ts, kts.nam_nhap_hoc
        FROM lop_chuyen_nganh l
        JOIN chuyen_nganh cn ON cn.id = l.chuyen_nganh_id
        JOIN khoa k ON k.id = cn.khoa_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        WHERE l.id = ?
        """,
        (lop_id,),
    ).fetchone()
    return dict(row) if row else None


def get_lop_cn_by_code(conn: sqlite3.Connection, ma_lop: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM lop_chuyen_nganh WHERE ma_lop = ?", (ma_lop,)
    ).fetchone()
    return dict(row) if row else None


def get_lop_cn_by_pair(
    conn: sqlite3.Connection, chuyen_nganh_id: int, khoa_ts_id: int
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM lop_chuyen_nganh WHERE chuyen_nganh_id = ? AND khoa_ts_id = ?",
        (chuyen_nganh_id, khoa_ts_id),
    ).fetchone()
    return dict(row) if row else None


def create_lop_chuyen_nganh(
    conn: sqlite3.Connection,
    ma_lop: str,
    ten_lop: str,
    chuyen_nganh_id: int,
    khoa_ts_id: int,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO lop_chuyen_nganh (ma_lop, ten_lop, chuyen_nganh_id, khoa_ts_id, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (ma_lop, ten_lop, chuyen_nganh_id, khoa_ts_id, now_iso),
    )
    return int(cur.lastrowid)


def update_lop_chuyen_nganh(
    conn: sqlite3.Connection,
    lop_id: int,
    ma_lop: str,
    ten_lop: str,
    chuyen_nganh_id: int,
    khoa_ts_id: int,
) -> None:
    conn.execute(
        """
        UPDATE lop_chuyen_nganh
        SET ma_lop = ?, ten_lop = ?, chuyen_nganh_id = ?, khoa_ts_id = ?
        WHERE id = ?
        """,
        (ma_lop, ten_lop, chuyen_nganh_id, khoa_ts_id, lop_id),
    )


def count_lop_cn_students(conn: sqlite3.Connection, lop_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM sinh_vien WHERE lop_cn_id = ?", (lop_id,)
        ).fetchone()[0]
    )


def count_lop_cn_lhp(conn: sqlite3.Connection, lop_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM lop_hp_lop_cn WHERE lop_cn_id = ?", (lop_id,)
        ).fetchone()[0]
    )


def delete_lop_chuyen_nganh(conn: sqlite3.Connection, lop_id: int) -> None:
    conn.execute("DELETE FROM lop_chuyen_nganh WHERE id = ?", (lop_id,))


# --- Môn học ---
def list_mon_hoc(
    conn: sqlite3.Connection,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where_sql = ""
    params: list[Any] = []
    if search:
        like = f"%{search}%"
        where_sql = "WHERE ma_mon LIKE ? OR ten_mon LIKE ?"
        params.extend([like, like])

    if limit is None:
        rows = conn.execute(
            f"SELECT * FROM mon_hoc {where_sql} ORDER BY ma_mon", params
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(f"SELECT COUNT(*) FROM mon_hoc {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"SELECT * FROM mon_hoc {where_sql} ORDER BY ma_mon LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_mon_hoc_by_id(conn: sqlite3.Connection, mon_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM mon_hoc WHERE id = ?", (mon_id,)).fetchone()
    return dict(row) if row else None


def get_mon_hoc_by_code(conn: sqlite3.Connection, ma_mon: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM mon_hoc WHERE ma_mon = ?", (ma_mon,)).fetchone()
    return dict(row) if row else None


def create_mon_hoc(
    conn: sqlite3.Connection, ma_mon: str, ten_mon: str, so_tin_chi: int, now_iso: str
) -> int:
    cur = conn.execute(
        "INSERT INTO mon_hoc (ma_mon, ten_mon, so_tin_chi, created_at) VALUES (?, ?, ?, ?)",
        (ma_mon, ten_mon, so_tin_chi, now_iso),
    )
    return int(cur.lastrowid)


def update_mon_hoc(
    conn: sqlite3.Connection, mon_id: int, ma_mon: str, ten_mon: str, so_tin_chi: int
) -> None:
    conn.execute(
        "UPDATE mon_hoc SET ma_mon = ?, ten_mon = ?, so_tin_chi = ? WHERE id = ?",
        (ma_mon, ten_mon, so_tin_chi, mon_id),
    )


def count_mon_hoc_references(conn: sqlite3.Connection, mon_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM lop_hoc_phan WHERE mon_hoc_id = ?", (mon_id,)
        ).fetchone()[0]
    )


def delete_mon_hoc(conn: sqlite3.Connection, mon_id: int) -> None:
    conn.execute("DELETE FROM mon_hoc WHERE id = ?", (mon_id,))


# --- Học kỳ ---
def list_hoc_ky(
    conn: sqlite3.Connection,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where_sql = ""
    params: list[Any] = []
    if search:
        like = f"%{search}%"
        where_sql = "WHERE nam_hoc LIKE ? OR ten_hoc_ky LIKE ?"
        params.extend([like, like])

    if limit is None:
        rows = conn.execute(
            f"SELECT * FROM hoc_ky {where_sql} ORDER BY nam_bat_dau DESC, so_hoc_ky DESC",
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(f"SELECT COUNT(*) FROM hoc_ky {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT * FROM hoc_ky {where_sql}
        ORDER BY nam_bat_dau DESC, so_hoc_ky DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_hoc_ky_by_id(conn: sqlite3.Connection, hk_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM hoc_ky WHERE id = ?", (hk_id,)).fetchone()
    return dict(row) if row else None


def get_hoc_ky_by_year_term(
    conn: sqlite3.Connection, nam_bat_dau: int, so_hoc_ky: int
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM hoc_ky WHERE nam_bat_dau = ? AND so_hoc_ky = ?",
        (nam_bat_dau, so_hoc_ky),
    ).fetchone()
    return dict(row) if row else None


def create_hoc_ky(
    conn: sqlite3.Connection,
    nam_bat_dau: int,
    so_hoc_ky: int,
    ngay_bat_dau: str,
    ngay_ket_thuc: str,
    han_khoa_diem: str,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO hoc_ky (
            nam_bat_dau, so_hoc_ky, ngay_bat_dau, ngay_ket_thuc, han_khoa_diem, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (nam_bat_dau, so_hoc_ky, ngay_bat_dau, ngay_ket_thuc, han_khoa_diem, now_iso),
    )
    return int(cur.lastrowid)


def update_hoc_ky(
    conn: sqlite3.Connection,
    hk_id: int,
    *,
    nam_bat_dau: int,
    so_hoc_ky: int,
    ngay_bat_dau: str,
    ngay_ket_thuc: str,
    han_khoa_diem: str,
) -> None:
    conn.execute(
        """
        UPDATE hoc_ky
        SET nam_bat_dau = ?, so_hoc_ky = ?, ngay_bat_dau = ?, ngay_ket_thuc = ?, han_khoa_diem = ?
        WHERE id = ?
        """,
        (nam_bat_dau, so_hoc_ky, ngay_bat_dau, ngay_ket_thuc, han_khoa_diem, hk_id),
    )


def count_hoc_ky_references(conn: sqlite3.Connection, hk_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM lop_hoc_phan WHERE hoc_ky_id = ?", (hk_id,)
        ).fetchone()[0]
    )


def delete_hoc_ky(conn: sqlite3.Connection, hk_id: int) -> None:
    conn.execute("DELETE FROM hoc_ky WHERE id = ?", (hk_id,))
