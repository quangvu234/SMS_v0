from __future__ import annotations

import sqlite3
from typing import Any


def count_overview_stats(conn: sqlite3.Connection) -> dict[str, int]:
    """Đếm số lượng cơ bản cho trang chủ (không phải dashboard nâng cao)."""
    sv = conn.execute("SELECT COUNT(*) FROM sinh_vien").fetchone()[0]
    gv = conn.execute("SELECT COUNT(*) FROM giang_vien").fetchone()[0]
    lhp = conn.execute("SELECT COUNT(*) FROM lop_hoc_phan").fetchone()[0]
    pending = conn.execute(
        "SELECT COUNT(*) FROM yeu_cau_sua_diem WHERE trang_thai = 'CHO_DUYET'"
    ).fetchone()[0]
    return {
        "sinh_vien": int(sv),
        "giang_vien": int(gv),
        "lop_hoc_phan": int(lhp),
        "yeu_cau_cho_duyet": int(pending),
    }


def list_distinct_academic_years(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT DISTINCT nam_bat_dau, nam_hoc FROM hoc_ky ORDER BY nam_bat_dau DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def list_lhp_for_transcript(
    conn: sqlite3.Connection,
    *,
    hoc_ky_id: int | None = None,
    nam_bat_dau: int | None = None,
    so_hoc_ky: int | None = None,
    khoa_ts_id: int | None = None,
    mon_hoc_id: int | None = None,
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
    if nam_bat_dau is not None:
        where.append("hk.nam_bat_dau = ?")
        params.append(nam_bat_dau)
    if so_hoc_ky is not None:
        where.append("hk.so_hoc_ky = ?")
        params.append(so_hoc_ky)
    if khoa_ts_id is not None:
        where.append("lhp.khoa_ts_id = ?")
        params.append(khoa_ts_id)
    if mon_hoc_id is not None:
        where.append("lhp.mon_hoc_id = ?")
        params.append(mon_hoc_id)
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
        SELECT lhp.id, lhp.ma_lhp, lhp.so_tin_chi_snapshot, lhp.trang_thai_diem, lhp.ngay_khoa,
               mh.ma_mon, mh.ten_mon,
               hk.nam_hoc, hk.ten_hoc_ky,
               gv.ma_gv, gv.ho_ten AS gv_ho_ten,
               kts.ma_khoa_ts,
               (SELECT COUNT(*) FROM ket_qua_hoc_tap kq WHERE kq.lop_hoc_phan_id = lhp.id) AS si_so,
               (SELECT COUNT(*) FROM ket_qua_hoc_tap kq WHERE kq.lop_hoc_phan_id = lhp.id AND kq.diem_tk_100 IS NOT NULL) AS so_du_diem
        {base_join}
        {where_sql}
        ORDER BY hk.nam_bat_dau DESC, hk.so_hoc_ky DESC, lhp.ma_lhp
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_lhp_transcript_rows(
    conn: sqlite3.Connection,
    lhp_id: int,
    *,
    lop_cn_id: int | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int, dict[str, int]]:
    """
    Truy vấn bảng điểm lớp học phần (chỉ các cột không nhạy cảm theo NFR-05).
    Trả về (rows, total, summary_counts).
    """
    where = ["kq.lop_hoc_phan_id = ?"]
    params: list[Any] = [lhp_id]
    if lop_cn_id is not None:
        where.append("sv.lop_cn_id = ?")
        params.append(lop_cn_id)
    if search:
        like = f"%{search}%"
        where.append("(sv.ma_sv LIKE ? OR sv.ho_ten LIKE ?)")
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(where)}"
    base_join = """
        FROM ket_qua_hoc_tap kq
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
    """

    agg = conn.execute(
        f"""
        SELECT COUNT(*) AS si_so,
               SUM(CASE WHEN kq.diem_tk_100 IS NOT NULL THEN 1 ELSE 0 END) AS du_diem,
               SUM(CASE WHEN kq.dat = 1 THEN 1 ELSE 0 END) AS so_dat,
               SUM(CASE WHEN kq.dat = 0 THEN 1 ELSE 0 END) AS so_chua_dat
        {base_join}
        {where_sql}
        """,
        params,
    ).fetchone()

    total = int(agg["si_so"] or 0)
    summary = {
        "si_so": total,
        "du_diem": int(agg["du_diem"] or 0),
        "so_dat": int(agg["so_dat"] or 0),
        "so_chua_dat": int(agg["so_chua_dat"] or 0),
    }

    rows = conn.execute(
        f"""
        SELECT kq.id, kq.nguon_ghi_danh,
               kq.diem_cc_10, kq.diem_gk_10, kq.diem_ck_10,
               kq.diem_tk_100, kq.dat, kq.xep_loai,
               sv.id AS sinh_vien_id, sv.ma_sv, sv.ho_ten, sv.trang_thai AS sv_trang_thai,
               l.ma_lop, l.ten_lop, kts.ma_khoa_ts
        {base_join}
        {where_sql}
        ORDER BY sv.ma_sv
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total, summary


def list_lhp_distinct_student_classes(
    conn: sqlite3.Connection, lhp_id: int
) -> list[dict[str, Any]]:
    """Lấy danh sách lớp chuyên ngành gốc của học viên trong LHP (bao gồm HV học lại khóa trước)."""
    rows = conn.execute(
        """
        SELECT DISTINCT l.id, l.ma_lop, l.ten_lop, kts.ma_khoa_ts
        FROM ket_qua_hoc_tap kq
        JOIN sinh_vien sv ON sv.id = kq.sinh_vien_id
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        WHERE kq.lop_hoc_phan_id = ?
        ORDER BY l.ma_lop
        """,
        (lhp_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_students_public_directory(
    conn: sqlite3.Connection,
    *,
    khoa_id: int | None = None,
    chuyen_nganh_id: int | None = None,
    khoa_ts_id: int | None = None,
    lop_cn_id: int | None = None,
    search: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """
    Danh sách học viên chỉ gồm các trường học tập không nhạy cảm (NFR-05: không ngày sinh, email, SĐT, quê quán).
    """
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
    """

    total = int(
        conn.execute(f"SELECT COUNT(*) {base_join} {where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"""
        SELECT sv.id, sv.ma_sv, sv.ho_ten, sv.trang_thai,
               l.id AS lop_cn_id, l.ma_lop, l.ten_lop,
               cn.ma_cn, cn.ten_cn,
               k.ma_khoa, k.ten_khoa,
               kts.ma_khoa_ts, kts.nam_nhap_hoc
        {base_join}
        {where_sql}
        ORDER BY sv.ma_sv
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_student_public_header(
    conn: sqlite3.Connection, sinh_vien_id: int
) -> dict[str, Any] | None:
    """Thông tin tiêu đề bảng điểm cá nhân (loại bỏ mọi PII liên hệ/ngày sinh theo NFR-05)."""
    row = conn.execute(
        """
        SELECT sv.id, sv.ma_sv, sv.ho_ten, sv.trang_thai,
               l.id AS lop_cn_id, l.ma_lop, l.ten_lop,
               cn.ma_cn, cn.ten_cn,
               k.ma_khoa, k.ten_khoa,
               kts.ma_khoa_ts, kts.nam_nhap_hoc
        FROM sinh_vien sv
        JOIN lop_chuyen_nganh l ON l.id = sv.lop_cn_id
        JOIN chuyen_nganh cn ON cn.id = l.chuyen_nganh_id
        JOIN khoa k ON k.id = cn.khoa_id
        JOIN khoa_tuyen_sinh kts ON kts.id = l.khoa_ts_id
        WHERE sv.id = ?
        """,
        (sinh_vien_id,),
    ).fetchone()
    return dict(row) if row else None


def fetch_enrollments_for_students(
    conn: sqlite3.Connection, sinh_vien_ids: list[int]
) -> list[dict[str, Any]]:
    """
    Truy vấn hàng loạt toàn bộ kết quả học tập của một trang học viên (tránh N+1).
    Đánh dấu luôn is_official = 1 cho lần học chính thức gần nhất đã đủ ĐTK của mỗi (sinh_vien_id, mon_hoc_id).
    """
    if not sinh_vien_ids:
        return []
    placeholders = ",".join("?" for _ in sinh_vien_ids)
    rows = conn.execute(
        f"""
        WITH ranked AS (
            SELECT kq.id AS ket_qua_id,
                   CASE
                       WHEN kq.diem_tk_100 IS NOT NULL THEN
                           ROW_NUMBER() OVER (
                               PARTITION BY kq.sinh_vien_id, kq.mon_hoc_id,
                                            CASE WHEN kq.diem_tk_100 IS NOT NULL THEN 1 ELSE 0 END
                               ORDER BY hk.ngay_bat_dau DESC, hk.nam_bat_dau DESC,
                                        hk.so_hoc_ky DESC, hk.id DESC, kq.id DESC
                           )
                       ELSE NULL
                   END AS official_rn
            FROM ket_qua_hoc_tap kq
            JOIN hoc_ky hk ON hk.id = kq.hoc_ky_id
            WHERE kq.sinh_vien_id IN ({placeholders})
        )
        SELECT kq.id AS ket_qua_id, kq.sinh_vien_id, kq.mon_hoc_id, kq.hoc_ky_id,
               kq.lop_hoc_phan_id, kq.nguon_ghi_danh,
               kq.diem_cc_10, kq.diem_gk_10, kq.diem_ck_10,
               kq.diem_tk_100, kq.dat, kq.xep_loai,
               lhp.ma_lhp, lhp.so_tin_chi_snapshot, lhp.trang_thai_diem,
               mh.ma_mon, mh.ten_mon,
               hk.nam_bat_dau, hk.nam_hoc, hk.so_hoc_ky, hk.ten_hoc_ky, hk.ngay_bat_dau,
               CASE WHEN r.official_rn = 1 THEN 1 ELSE 0 END AS is_official
        FROM ket_qua_hoc_tap kq
        JOIN ranked r ON r.ket_qua_id = kq.id
        JOIN lop_hoc_phan lhp ON lhp.id = kq.lop_hoc_phan_id
        JOIN mon_hoc mh ON mh.id = kq.mon_hoc_id
        JOIN hoc_ky hk ON hk.id = kq.hoc_ky_id
        WHERE kq.sinh_vien_id IN ({placeholders})
        ORDER BY kq.sinh_vien_id, hk.ngay_bat_dau ASC, hk.nam_bat_dau ASC, hk.so_hoc_ky ASC, mh.ma_mon, kq.id
        """,
        [*sinh_vien_ids, *sinh_vien_ids],
    ).fetchall()
    return [dict(r) for r in rows]
