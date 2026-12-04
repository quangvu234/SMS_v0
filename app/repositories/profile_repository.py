from __future__ import annotations

import sqlite3
from typing import Any


def get_sinh_vien_by_id(conn: sqlite3.Connection, sinh_vien_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM sinh_vien WHERE id = ?", (sinh_vien_id,)).fetchone()
    return dict(row) if row else None


def get_sinh_vien_by_code(conn: sqlite3.Connection, ma_sv: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM sinh_vien WHERE ma_sv = ?", (ma_sv,)).fetchone()
    return dict(row) if row else None


def get_sinh_vien_detail(conn: sqlite3.Connection, sinh_vien_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT sv.*,
               l.ma_lop, l.ten_lop,
               cn.id AS chuyen_nganh_id, cn.ma_cn, cn.ten_cn,
               k.id AS khoa_id, k.ma_khoa, k.ten_khoa,
               kts.id AS khoa_ts_id, kts.ma_khoa_ts, kts.ten_khoa_ts, kts.nam_nhap_hoc,
               tk.id AS tai_khoan_id, tk.username, tk.is_active, tk.must_change_password
        FROM sinh_vien sv
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN chuyen_nganh cn ON cn.id = l.chuyen_nganh_id
        JOIN khoa k ON k.id = cn.khoa_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        LEFT JOIN tai_khoan tk ON tk.sinh_vien_id = sv.id
        WHERE sv.id = ?
        """,
        (sinh_vien_id,),
    ).fetchone()
    return dict(row) if row else None


def list_sinh_vien(
    conn: sqlite3.Connection,
    *,
    khoa_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_ts_id: int | None = None,
    lop_cn_id: int | None = None,
    trang_thai: str | None = None,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    where: list[str] = []
    params: list[Any] = []
    if khoa_id is not None:
        where.append("k.id = ?")
        params.append(khoa_id)
    if chuyen_nganh_id is not None:
        where.append("cn.id = ?")
        params.append(chuyen_nganh_id)
    if khoa_ts_id is not None:
        where.append("kts.id = ?")
        params.append(khoa_ts_id)
    if lop_cn_id is not None:
        where.append("sv.lop_cn_id = ?")
        params.append(lop_cn_id)
    if trang_thai:
        where.append("sv.trang_thai = ?")
        params.append(trang_thai)
    if search:
        like = f"%{search}%"
        where.append("(sv.ma_sv LIKE ? OR sv.ho_ten LIKE ?)")
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    base_join = """
        FROM sinh_vien sv
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN chuyen_nganh cn ON cn.id = l.chuyen_nganh_id
        JOIN khoa k ON k.id = cn.khoa_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        LEFT JOIN tai_khoan tk ON tk.sinh_vien_id = sv.id
    """

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT sv.*,
               l.ma_lop, l.ten_lop,
               cn.ma_cn, cn.ten_cn,
               k.ma_khoa, k.ten_khoa,
               kts.ma_khoa_ts, kts.nam_nhap_hoc,
               tk.id AS tai_khoan_id, tk.is_active
        {base_join}
        {where_sql}
        ORDER BY sv.ma_sv
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def create_sinh_vien(
    conn: sqlite3.Connection,
    *,
    ma_sv: str,
    ho_ten: str,
    ngay_sinh: str,
    gioi_tinh: str,
    email: str | None,
    sdt: str | None,
    que_quan: str | None,
    lop_cn_id: int,
    trang_thai: str,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO sinh_vien (
            ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, sdt, que_quan,
            lop_cn_id, trang_thai, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ma_sv,
            ho_ten,
            ngay_sinh,
            gioi_tinh,
            email,
            sdt,
            que_quan,
            lop_cn_id,
            trang_thai,
            now_iso,
            now_iso,
        ),
    )
    return int(cur.lastrowid)


def update_sinh_vien(
    conn: sqlite3.Connection,
    sinh_vien_id: int,
    *,
    ho_ten: str,
    ngay_sinh: str,
    gioi_tinh: str,
    email: str | None,
    sdt: str | None,
    que_quan: str | None,
    lop_cn_id: int,
    trang_thai: str,
    now_iso: str,
) -> None:
    conn.execute(
        """
        UPDATE sinh_vien
        SET ho_ten = ?, ngay_sinh = ?, gioi_tinh = ?, email = ?, sdt = ?,
            que_quan = ?, lop_cn_id = ?, trang_thai = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            ho_ten,
            ngay_sinh,
            gioi_tinh,
            email,
            sdt,
            que_quan,
            lop_cn_id,
            trang_thai,
            now_iso,
            sinh_vien_id,
        ),
    )


def count_sinh_vien_enrollments(conn: sqlite3.Connection, sinh_vien_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM ket_qua_hoc_tap WHERE sinh_vien_id = ?",
            (sinh_vien_id,),
        ).fetchone()[0]
    )


def delete_sinh_vien(conn: sqlite3.Connection, sinh_vien_id: int) -> None:
    conn.execute("DELETE FROM sinh_vien WHERE id = ?", (sinh_vien_id,))


# --- Giảng viên ---
def get_giang_vien_by_id(conn: sqlite3.Connection, giang_vien_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM giang_vien WHERE id = ?", (giang_vien_id,)).fetchone()
    return dict(row) if row else None


def get_giang_vien_by_code(conn: sqlite3.Connection, ma_gv: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM giang_vien WHERE ma_gv = ?", (ma_gv,)).fetchone()
    return dict(row) if row else None


def get_giang_vien_detail(conn: sqlite3.Connection, giang_vien_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT gv.*, k.ma_khoa, k.ten_khoa,
               tk.id AS tai_khoan_id, tk.username, tk.is_active, tk.must_change_password
        FROM giang_vien gv
        JOIN khoa k ON k.id = gv.khoa_id
        LEFT JOIN tai_khoan tk ON tk.giang_vien_id = gv.id
        WHERE gv.id = ?
        """,
        (giang_vien_id,),
    ).fetchone()
    return dict(row) if row else None


def list_giang_vien(
    conn: sqlite3.Connection,
    *,
    khoa_id: int | None = None,
    search: str | None = None,
    limit: int | None = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int] | list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if khoa_id is not None:
        where.append("gv.khoa_id = ?")
        params.append(khoa_id)
    if search:
        like = f"%{search}%"
        where.append("(gv.ma_gv LIKE ? OR gv.ho_ten LIKE ?)")
        params.extend([like, like])
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    base_join = """
        FROM giang_vien gv
        JOIN khoa k ON k.id = gv.khoa_id
        LEFT JOIN tai_khoan tk ON tk.giang_vien_id = gv.id
    """

    if limit is None:
        rows = conn.execute(
            f"""
            SELECT gv.*, k.ma_khoa, k.ten_khoa, tk.id AS tai_khoan_id, tk.is_active
            {base_join}
            {where_sql}
            ORDER BY gv.ma_gv
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT gv.*, k.ma_khoa, k.ten_khoa, tk.id AS tai_khoan_id, tk.is_active
        {base_join}
        {where_sql}
        ORDER BY gv.ma_gv
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def create_giang_vien(
    conn: sqlite3.Connection,
    *,
    ma_gv: str,
    ho_ten: str,
    khoa_id: int,
    email: str | None,
    sdt: str | None,
    hoc_vi: str | None,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO giang_vien (
            ma_gv, ho_ten, khoa_id, email, sdt, hoc_vi, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ma_gv, ho_ten, khoa_id, email, sdt, hoc_vi, now_iso, now_iso),
    )
    return int(cur.lastrowid)


def update_giang_vien(
    conn: sqlite3.Connection,
    giang_vien_id: int,
    *,
    ho_ten: str,
    khoa_id: int,
    email: str | None,
    sdt: str | None,
    hoc_vi: str | None,
    now_iso: str,
) -> None:
    conn.execute(
        """
        UPDATE giang_vien
        SET ho_ten = ?, khoa_id = ?, email = ?, sdt = ?, hoc_vi = ?, updated_at = ?
        WHERE id = ?
        """,
        (ho_ten, khoa_id, email, sdt, hoc_vi, now_iso, giang_vien_id),
    )


def count_giang_vien_references(conn: sqlite3.Connection, giang_vien_id: int) -> int:
    lhp_cnt = conn.execute(
        "SELECT COUNT(*) FROM lop_hoc_phan WHERE giang_vien_id = ?", (giang_vien_id,)
    ).fetchone()[0]
    yc_cnt = conn.execute(
        "SELECT COUNT(*) FROM yeu_cau_sua_diem WHERE giang_vien_id = ?", (giang_vien_id,)
    ).fetchone()[0]
    return int(lhp_cnt) + int(yc_cnt)


def delete_giang_vien(conn: sqlite3.Connection, giang_vien_id: int) -> None:
    conn.execute("DELETE FROM giang_vien WHERE id = ?", (giang_vien_id,))
