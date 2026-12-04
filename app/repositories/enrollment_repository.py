from __future__ import annotations

import sqlite3
from typing import Any


def get_by_id(conn: sqlite3.Connection, ket_qua_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT kq.*,
               sv.ma_sv, sv.ho_ten, sv.trang_thai AS sv_trang_thai,
               l.ma_lop, l.ten_lop,
               lhp.ma_lhp, lhp.giang_vien_id, lhp.trang_thai_diem, lhp.so_tin_chi_snapshot,
               hk.nam_hoc, hk.ten_hoc_ky, hk.han_khoa_diem,
               mh.ma_mon, mh.ten_mon
        FROM ket_qua_hoc_tap kq
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN hoc_ky hk ON hk.id = lhp.hoc_ky_id
        JOIN mon_hoc mh ON mh.id = lhp.mon_hoc_id
        WHERE kq.id = ?
        """,
        (ket_qua_id,),
    ).fetchone()
    return dict(row) if row else None


def get_by_student_subject_semester(
    conn: sqlite3.Connection, sinh_vien_id: int, mon_hoc_id: int, hoc_ky_id: int
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT kq.*, lhp.ma_lhp
        FROM ket_qua_hoc_tap kq
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        WHERE kq.sinh_vien_id = ? AND kq.mon_hoc_id = ? AND kq.hoc_ky_id = ?
        """,
        (sinh_vien_id, mon_hoc_id, hoc_ky_id),
    ).fetchone()
    return dict(row) if row else None


def get_latest_official_result_for_subject(
    conn: sqlite3.Connection, sinh_vien_id: int, mon_hoc_id: int
) -> dict[str, Any] | None:
    """Lấy lần học chính thức gần nhất đã có đủ ĐTK cho (sinh_vien, mon_hoc) theo D08 / BRL-21."""
    row = conn.execute(
        """
        SELECT kq.*, lhp.ma_lhp, lhp.trang_thai_diem,
               hk.nam_bat_dau, hk.so_hoc_ky, hk.ngay_bat_dau, hk.nam_hoc, hk.ten_hoc_ky
        FROM ket_qua_hoc_tap kq
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN hoc_ky hk ON hk.id = kq.hoc_ky_id
        WHERE kq.sinh_vien_id = ?
          AND kq.mon_hoc_id = ?
          AND kq.diem_tk_100 IS NOT NULL
        ORDER BY hk.ngay_bat_dau DESC, hk.nam_bat_dau DESC, hk.so_hoc_ky DESC, hk.id DESC, kq.id DESC
        LIMIT 1
        """,
        (sinh_vien_id, mon_hoc_id),
    ).fetchone()
    return dict(row) if row else None


def list_active_students_in_classes(
    conn: sqlite3.Connection, lop_cn_ids: list[int]
) -> list[dict[str, Any]]:
    if not lop_cn_ids:
        return []
    placeholders = ",".join("?" for _ in lop_cn_ids)
    rows = conn.execute(
        f"""
        SELECT sv.id, sv.ma_sv, sv.ho_ten, sv.lop_cn_id, l.ma_lop
        FROM sinh_vien sv
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        WHERE sv.lop_cn_id IN ({placeholders})
          AND sv.trang_thai = 'DANG_HOC'
        ORDER BY sv.ma_sv
        """,
        lop_cn_ids,
    ).fetchall()
    return [dict(r) for r in rows]


def create_enrollment(
    conn: sqlite3.Connection,
    *,
    lop_hoc_phan_id: int,
    mon_hoc_id: int,
    hoc_ky_id: int,
    sinh_vien_id: int,
    nguon_ghi_danh: str,
    now_iso: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO ket_qua_hoc_tap (
            lop_hoc_phan_id, mon_hoc_id, hoc_ky_id, sinh_vien_id,
            nguon_ghi_danh, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lop_hoc_phan_id,
            mon_hoc_id,
            hoc_ky_id,
            sinh_vien_id,
            nguon_ghi_danh,
            now_iso,
            now_iso,
        ),
    )
    return int(cur.lastrowid)


def list_by_lhp(
    conn: sqlite3.Connection,
    lop_hoc_phan_id: int,
    *,
    lop_cn_id: int | None = None,
) -> list[dict[str, Any]]:
    where = ["kq.lop_hoc_phan_id = ?"]
    params: list[Any] = [lop_hoc_phan_id]
    if lop_cn_id is not None:
        where.append("sv.lop_cn_id = ?")
        params.append(lop_cn_id)

    rows = conn.execute(
        f"""
        SELECT kq.*, sv.ma_sv, sv.ho_ten, sv.trang_thai AS sv_trang_thai,
               l.id AS lop_cn_id, l.ma_lop, l.ten_lop,
               kts.ma_khoa_ts
        FROM ket_qua_hoc_tap kq
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        WHERE {' AND '.join(where)}
        ORDER BY sv.ma_sv
        """,
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def count_grade_history_or_requests(conn: sqlite3.Connection, ket_qua_id: int) -> int:
    hist = conn.execute(
        "SELECT COUNT(*) FROM lich_su_sua_diem WHERE ket_qua_id = ?", (ket_qua_id,)
    ).fetchone()[0]
    reqs = conn.execute(
        "SELECT COUNT(*) FROM yeu_cau_sua_diem WHERE ket_qua_id = ?", (ket_qua_id,)
    ).fetchone()[0]
    return int(hist) + int(reqs)


def delete_enrollment(conn: sqlite3.Connection, ket_qua_id: int) -> None:
    conn.execute("DELETE FROM ket_qua_hoc_tap WHERE id = ?", (ket_qua_id,))


def list_eligible_retake_candidates(
    conn: sqlite3.Connection,
    *,
    mon_hoc_id: int,
    hoc_ky_id: int,
    target_nam_nhap_hoc: int,
    search: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """
    Tìm các học viên khóa trước (nam_nhap_hoc < target_nam_nhap_hoc), đang học,
    chưa ghi danh môn này trong hoc_ky_id, và có kết quả chính thức gần nhất
    đã đủ điểm, ĐÃ KHÓA và KHÔNG ĐẠT (dat = 0).
    """
    where_search = ""
    params: list[Any] = [
        mon_hoc_id,
        target_nam_nhap_hoc,
        mon_hoc_id,
        hoc_ky_id,
    ]
    if search:
        like = f"%{search}%"
        where_search = "AND (sv.ma_sv LIKE ? OR sv.ho_ten LIKE ?)"
        params.extend([like, like])
    params.append(limit)

    rows = conn.execute(
        f"""
        WITH ranked_official AS (
            SELECT kq.sinh_vien_id,
                   kq.diem_tk_100,
                   kq.dat,
                   lhp.trang_thai_diem,
                   lhp.ma_lhp,
                   hk.nam_hoc,
                   hk.ten_hoc_ky,
                   ROW_NUMBER() OVER (
                       PARTITION BY kq.sinh_vien_id
                       ORDER BY hk.ngay_bat_dau DESC, hk.nam_bat_dau DESC,
                                hk.so_hoc_ky DESC, hk.id DESC, kq.id DESC
                   ) AS rn
            FROM ket_qua_hoc_tap kq
            JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
            JOIN hoc_ky hk ON hk.id = kq.hoc_ky_id
            WHERE kq.mon_hoc_id = ?
              AND kq.diem_tk_100 IS NOT NULL
        )
        SELECT sv.id AS sinh_vien_id, sv.ma_sv, sv.ho_ten,
               l.ma_lop, kts.ma_khoa_ts, kts.nam_nhap_hoc,
               ro.diem_tk_100 AS official_tk_100,
               ro.ma_lhp AS prev_ma_lhp,
               ro.nam_hoc AS prev_nam_hoc,
               ro.ten_hoc_ky AS prev_ten_hoc_ky
        FROM sinh_vien sv
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        JOIN ranked_official ro ON ro.sinh_vien_id = sv.id AND ro.rn = 1
        WHERE sv.trang_thai = 'DANG_HOC'
          AND kts.nam_nhap_hoc < ?
          AND ro.dat = 0
          AND ro.trang_thai_diem = 'DA_KHOA'
          AND NOT EXISTS (
              SELECT 1 FROM ket_qua_hoc_tap cur
              WHERE cur.sinh_vien_id = sv.id
                AND cur.mon_hoc_id = ?
                AND cur.hoc_ky_id = ?
          )
          {where_search}
        ORDER BY kts.nam_nhap_hoc, sv.ma_sv
        LIMIT ?
        """,
        params,
    ).fetchall()
    return [dict(r) for r in rows]
