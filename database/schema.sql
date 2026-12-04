PRAGMA foreign_keys = ON;

-- 1. Khoa
CREATE TABLE IF NOT EXISTS khoa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_khoa TEXT NOT NULL UNIQUE,
    ten_khoa TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 2. Chuyên ngành
CREATE TABLE IF NOT EXISTS chuyen_nganh (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_cn TEXT NOT NULL UNIQUE,
    ten_cn TEXT NOT NULL,
    khoa_id INTEGER NOT NULL REFERENCES khoa(id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL
);

-- 3. Khóa tuyển sinh
CREATE TABLE IF NOT EXISTS khoa_tuyen_sinh (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_khoa_ts TEXT NOT NULL UNIQUE,
    ten_khoa_ts TEXT NOT NULL,
    nam_nhap_hoc INTEGER NOT NULL CHECK(nam_nhap_hoc >= 1990 AND nam_nhap_hoc <= 2100),
    created_at TEXT NOT NULL
);

-- 4. Lớp chuyên ngành (D01, BRL-02: mỗi (chuyên ngành, khóa) chỉ có 1 lớp)
CREATE TABLE IF NOT EXISTS lop_chuyen_nganh (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_lop TEXT NOT NULL UNIQUE,
    ten_lop TEXT NOT NULL,
    chuyen_nganh_id INTEGER NOT NULL REFERENCES chuyen_nganh(id) ON DELETE RESTRICT,
    khoa_ts_id INTEGER NOT NULL REFERENCES khoa_tuyen_sinh(id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL,
    UNIQUE(chuyen_nganh_id, khoa_ts_id)
);

-- 5. Học viên (không lưu dư thừa khoa/chuyên ngành/khóa)
CREATE TABLE IF NOT EXISTS sinh_vien (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_sv TEXT NOT NULL UNIQUE,
    ho_ten TEXT NOT NULL,
    ngay_sinh TEXT NOT NULL,
    gioi_tinh TEXT NOT NULL CHECK(gioi_tinh IN ('Nam', 'Nữ', 'Khác')),
    email TEXT,
    sdt TEXT,
    que_quan TEXT,
    lop_cn_id INTEGER NOT NULL REFERENCES lop_chuyen_nganh(id) ON DELETE RESTRICT,
    trang_thai TEXT NOT NULL DEFAULT 'DANG_HOC' CHECK(trang_thai IN ('DANG_HOC', 'DA_TOT_NGHIEP', 'THOI_HOC')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 6. Giảng viên
CREATE TABLE IF NOT EXISTS giang_vien (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_gv TEXT NOT NULL UNIQUE,
    ho_ten TEXT NOT NULL,
    khoa_id INTEGER NOT NULL REFERENCES khoa(id) ON DELETE RESTRICT,
    email TEXT,
    sdt TEXT,
    hoc_vi TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 7. Môn học
CREATE TABLE IF NOT EXISTS mon_hoc (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_mon TEXT NOT NULL UNIQUE,
    ten_mon TEXT NOT NULL,
    so_tin_chi INTEGER NOT NULL CHECK(so_tin_chi > 0),
    created_at TEXT NOT NULL
);

-- 8. Học kỳ (D25, BRL-06: mỗi năm 2 kỳ HK1, HK2)
CREATE TABLE IF NOT EXISTS hoc_ky (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nam_bat_dau INTEGER NOT NULL CHECK(nam_bat_dau >= 1990 AND nam_bat_dau <= 2100),
    nam_hoc TEXT GENERATED ALWAYS AS (CAST(nam_bat_dau AS TEXT) || '-' || CAST(nam_bat_dau + 1 AS TEXT)) STORED,
    so_hoc_ky INTEGER NOT NULL CHECK(so_hoc_ky IN (1, 2)),
    ten_hoc_ky TEXT GENERATED ALWAYS AS ('HK' || CAST(so_hoc_ky AS TEXT)) STORED,
    ngay_bat_dau TEXT NOT NULL,
    ngay_ket_thuc TEXT NOT NULL,
    han_khoa_diem TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(nam_bat_dau, so_hoc_ky),
    CHECK(ngay_ket_thuc > ngay_bat_dau),
    CHECK(han_khoa_diem >= ngay_bat_dau)
);

-- 9. Lớp học phần (D03-D05, D23, D27, D30, D31)
CREATE TABLE IF NOT EXISTS lop_hoc_phan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_lhp TEXT NOT NULL UNIQUE,
    mon_hoc_id INTEGER NOT NULL REFERENCES mon_hoc(id) ON DELETE RESTRICT,
    hoc_ky_id INTEGER NOT NULL REFERENCES hoc_ky(id) ON DELETE RESTRICT,
    giang_vien_id INTEGER NOT NULL REFERENCES giang_vien(id) ON DELETE RESTRICT,
    khoa_ts_id INTEGER NOT NULL REFERENCES khoa_tuyen_sinh(id) ON DELETE RESTRICT,
    so_tin_chi_snapshot INTEGER NOT NULL CHECK(so_tin_chi_snapshot > 0),
    trang_thai_diem TEXT NOT NULL DEFAULT 'CHUA_KHOA' CHECK(trang_thai_diem IN ('CHUA_KHOA', 'DA_KHOA')),
    ngay_khoa TEXT,
    nguon_khoa TEXT CHECK(nguon_khoa IN ('THU_CONG', 'TU_DONG') OR nguon_khoa IS NULL),
    created_at TEXT NOT NULL,
    UNIQUE(id, mon_hoc_id, hoc_ky_id),
    CHECK(
        (trang_thai_diem = 'CHUA_KHOA' AND ngay_khoa IS NULL AND nguon_khoa IS NULL)
        OR
        (trang_thai_diem = 'DA_KHOA' AND ngay_khoa IS NOT NULL AND nguon_khoa IS NOT NULL)
    )
);

-- 10. Danh sách lớp chuyên ngành tham gia lớp học phần (cố định khi tạo)
CREATE TABLE IF NOT EXISTS lop_hp_lop_cn (
    lop_hoc_phan_id INTEGER NOT NULL REFERENCES lop_hoc_phan(id) ON DELETE CASCADE,
    lop_cn_id INTEGER NOT NULL REFERENCES lop_chuyen_nganh(id) ON DELETE RESTRICT,
    PRIMARY KEY (lop_hoc_phan_id, lop_cn_id)
);

-- 11. Kết quả học tập (điểm thành phần lưu số nguyên 0..100 biểu diễn phần mười)
CREATE TABLE IF NOT EXISTS ket_qua_hoc_tap (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lop_hoc_phan_id INTEGER NOT NULL,
    mon_hoc_id INTEGER NOT NULL,
    hoc_ky_id INTEGER NOT NULL,
    sinh_vien_id INTEGER NOT NULL REFERENCES sinh_vien(id) ON DELETE RESTRICT,
    nguon_ghi_danh TEXT NOT NULL CHECK(nguon_ghi_danh IN ('AUTO', 'RETAKE')),
    diem_cc_10 INTEGER CHECK(diem_cc_10 IS NULL OR (diem_cc_10 >= 0 AND diem_cc_10 <= 100)),
    diem_gk_10 INTEGER CHECK(diem_gk_10 IS NULL OR (diem_gk_10 >= 0 AND diem_gk_10 <= 100)),
    diem_ck_10 INTEGER CHECK(diem_ck_10 IS NULL OR (diem_ck_10 >= 0 AND diem_ck_10 <= 100)),
    diem_tk_100 INTEGER GENERATED ALWAYS AS (
        CASE
            WHEN diem_cc_10 IS NOT NULL AND diem_gk_10 IS NOT NULL AND diem_ck_10 IS NOT NULL
            THEN diem_cc_10 + 3 * diem_gk_10 + 6 * diem_ck_10
            ELSE NULL
        END
    ) VIRTUAL,
    dat INTEGER GENERATED ALWAYS AS (
        CASE
            WHEN diem_cc_10 IS NOT NULL AND diem_gk_10 IS NOT NULL AND diem_ck_10 IS NOT NULL
            THEN CASE WHEN (diem_cc_10 + 3 * diem_gk_10 + 6 * diem_ck_10) >= 500 THEN 1 ELSE 0 END
            ELSE NULL
        END
    ) VIRTUAL,
    xep_loai TEXT GENERATED ALWAYS AS (
        CASE
            WHEN diem_cc_10 IS NULL OR diem_gk_10 IS NULL OR diem_ck_10 IS NULL THEN NULL
            WHEN (diem_cc_10 + 3 * diem_gk_10 + 6 * diem_ck_10) >= 900 THEN 'XUAT_SAC'
            WHEN (diem_cc_10 + 3 * diem_gk_10 + 6 * diem_ck_10) >= 800 THEN 'GIOI'
            WHEN (diem_cc_10 + 3 * diem_gk_10 + 6 * diem_ck_10) >= 700 THEN 'KHA'
            WHEN (diem_cc_10 + 3 * diem_gk_10 + 6 * diem_ck_10) >= 500 THEN 'TRUNG_BINH'
            ELSE 'YEU'
        END
    ) VIRTUAL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (lop_hoc_phan_id, mon_hoc_id, hoc_ky_id)
        REFERENCES lop_hoc_phan(id, mon_hoc_id, hoc_ky_id) ON DELETE RESTRICT,
    UNIQUE(lop_hoc_phan_id, sinh_vien_id),
    UNIQUE(sinh_vien_id, mon_hoc_id, hoc_ky_id)
);

-- 12. Tài khoản (D32-D34, BRL-23, BRL-24)
CREATE TABLE IF NOT EXISTS tai_khoan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('ADMIN', 'LECTURER', 'STUDENT')),
    sinh_vien_id INTEGER UNIQUE REFERENCES sinh_vien(id) ON DELETE RESTRICT,
    giang_vien_id INTEGER UNIQUE REFERENCES giang_vien(id) ON DELETE RESTRICT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    must_change_password INTEGER NOT NULL DEFAULT 1 CHECK(must_change_password IN (0, 1)),
    failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts >= 0),
    locked_until TEXT,
    session_version INTEGER NOT NULL DEFAULT 1 CHECK(session_version >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK(
        (role = 'ADMIN' AND sinh_vien_id IS NULL AND giang_vien_id IS NULL)
        OR (role = 'STUDENT' AND sinh_vien_id IS NOT NULL AND giang_vien_id IS NULL)
        OR (role = 'LECTURER' AND giang_vien_id IS NOT NULL AND sinh_vien_id IS NULL)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_tai_khoan_single_admin
    ON tai_khoan(role) WHERE role = 'ADMIN';

-- 13. Yêu cầu sửa điểm sau khóa (BRL-19, BRL-20)
CREATE TABLE IF NOT EXISTS yeu_cau_sua_diem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ket_qua_id INTEGER NOT NULL REFERENCES ket_qua_hoc_tap(id) ON DELETE RESTRICT,
    giang_vien_id INTEGER NOT NULL REFERENCES giang_vien(id) ON DELETE RESTRICT,
    new_diem_cc_10 INTEGER CHECK(new_diem_cc_10 IS NULL OR (new_diem_cc_10 >= 0 AND new_diem_cc_10 <= 100)),
    new_diem_gk_10 INTEGER CHECK(new_diem_gk_10 IS NULL OR (new_diem_gk_10 >= 0 AND new_diem_gk_10 <= 100)),
    new_diem_ck_10 INTEGER CHECK(new_diem_ck_10 IS NULL OR (new_diem_ck_10 >= 0 AND new_diem_ck_10 <= 100)),
    ly_do TEXT NOT NULL,
    trang_thai TEXT NOT NULL DEFAULT 'CHO_DUYET' CHECK(trang_thai IN ('CHO_DUYET', 'DA_DUYET', 'TU_CHOI')),
    admin_duyet_id INTEGER REFERENCES tai_khoan(id) ON DELETE RESTRICT,
    ghi_chu_duyet TEXT,
    ngay_tao TEXT NOT NULL,
    ngay_duyet TEXT,
    CHECK(new_diem_cc_10 IS NOT NULL OR new_diem_gk_10 IS NOT NULL OR new_diem_ck_10 IS NOT NULL)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_ycsd_one_pending
    ON yeu_cau_sua_diem(ket_qua_id) WHERE trang_thai = 'CHO_DUYET';

-- 14. Lịch sử thay đổi điểm (FR-31, BRL-26)
CREATE TABLE IF NOT EXISTS lich_su_sua_diem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ket_qua_id INTEGER NOT NULL REFERENCES ket_qua_hoc_tap(id) ON DELETE RESTRICT,
    yeu_cau_id INTEGER REFERENCES yeu_cau_sua_diem(id) ON DELETE RESTRICT,
    actor_account_id INTEGER REFERENCES tai_khoan(id) ON DELETE SET NULL,
    actor_username_snapshot TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK(actor_kind IN ('USER', 'SYSTEM')),
    old_diem_cc_10 INTEGER,
    old_diem_gk_10 INTEGER,
    old_diem_ck_10 INTEGER,
    new_diem_cc_10 INTEGER,
    new_diem_gk_10 INTEGER,
    new_diem_ck_10 INTEGER,
    nguon_thay_doi TEXT NOT NULL CHECK(nguon_thay_doi IN ('NHAP_DIEM', 'KHOA_THU_CONG', 'KHOA_TU_DONG', 'DUYET_YEU_CAU')),
    ghi_chu TEXT,
    created_at TEXT NOT NULL
);

-- 15. Nhật ký hệ thống (D42, FR-38, FR-39)
CREATE TABLE IF NOT EXISTS nhat_ky_he_thong (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_account_id INTEGER REFERENCES tai_khoan(id) ON DELETE SET NULL,
    actor_username_snapshot TEXT NOT NULL,
    actor_role_snapshot TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK(actor_kind IN ('USER', 'SYSTEM')),
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT,
    target_code_snapshot TEXT,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Indexes phục vụ tra cứu và bảng điểm (NFR-08)
CREATE INDEX IF NOT EXISTS idx_cn_khoa ON chuyen_nganh(khoa_id);
CREATE INDEX IF NOT EXISTS idx_lop_cn_khoa ON lop_chuyen_nganh(khoa_ts_id, chuyen_nganh_id);
CREATE INDEX IF NOT EXISTS idx_sv_lop ON sinh_vien(lop_cn_id, ma_sv);
CREATE INDEX IF NOT EXISTS idx_sv_ho_ten ON sinh_vien(ho_ten);
CREATE INDEX IF NOT EXISTS idx_gv_khoa ON giang_vien(khoa_id);
CREATE INDEX IF NOT EXISTS idx_hk_dates ON hoc_ky(ngay_bat_dau, nam_bat_dau, so_hoc_ky, id);
CREATE INDEX IF NOT EXISTS idx_lhp_hk ON lop_hoc_phan(hoc_ky_id, trang_thai_diem);
CREATE INDEX IF NOT EXISTS idx_lhp_gv ON lop_hoc_phan(giang_vien_id, hoc_ky_id);
CREATE INDEX IF NOT EXISTS idx_lhp_mon ON lop_hoc_phan(mon_hoc_id);
CREATE INDEX IF NOT EXISTS idx_kq_sv ON ket_qua_hoc_tap(sinh_vien_id, mon_hoc_id, hoc_ky_id);
CREATE INDEX IF NOT EXISTS idx_kq_lhp ON ket_qua_hoc_tap(lop_hoc_phan_id, sinh_vien_id);
CREATE INDEX IF NOT EXISTS idx_ycsd_status ON yeu_cau_sua_diem(trang_thai, ngay_tao);
CREATE INDEX IF NOT EXISTS idx_ycsd_gv ON yeu_cau_sua_diem(giang_vien_id, trang_thai);
CREATE INDEX IF NOT EXISTS idx_lssd_kq ON lich_su_sua_diem(ket_qua_id, created_at);
CREATE INDEX IF NOT EXISTS idx_nk_created ON nhat_ky_he_thong(created_at);
CREATE INDEX IF NOT EXISTS idx_nk_action ON nhat_ky_he_thong(action, created_at);

-- Triggers bảo vệ toàn vẹn dữ liệu

-- Không cho xóa Admin duy nhất
CREATE TRIGGER IF NOT EXISTS trg_prevent_delete_admin
BEFORE DELETE ON tai_khoan
FOR EACH ROW
WHEN OLD.role = 'ADMIN'
BEGIN
    SELECT RAISE(ABORT, 'Không thể xóa tài khoản Admin duy nhất.');
END;

-- Đảm bảo các lớp chuyên ngành trong LHP cùng khóa tuyển sinh với LHP (BRL-07)
CREATE TRIGGER IF NOT EXISTS trg_lhp_lop_cn_same_cohort
BEFORE INSERT ON lop_hp_lop_cn
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN (SELECT khoa_ts_id FROM lop_chuyen_nganh WHERE id = NEW.lop_cn_id)
             != (SELECT khoa_ts_id FROM lop_hoc_phan WHERE id = NEW.lop_hoc_phan_id)
        THEN RAISE(ABORT, 'Lớp chuyên ngành không cùng khóa tuyển sinh với lớp học phần.')
    END;
END;

-- Bảo vệ tính bất biến của lớp học phần (BRL-08, BRL-18)
CREATE TRIGGER IF NOT EXISTS trg_lhp_immutable_fields
BEFORE UPDATE ON lop_hoc_phan
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN OLD.ma_lhp != NEW.ma_lhp
          OR OLD.mon_hoc_id != NEW.mon_hoc_id
          OR OLD.hoc_ky_id != NEW.hoc_ky_id
          OR OLD.giang_vien_id != NEW.giang_vien_id
          OR OLD.khoa_ts_id != NEW.khoa_ts_id
          OR OLD.so_tin_chi_snapshot != NEW.so_tin_chi_snapshot
        THEN RAISE(ABORT, 'Không được thay đổi thông tin cố định của lớp học phần sau khi tạo.')
    END;
    SELECT CASE
        WHEN OLD.trang_thai_diem = 'DA_KHOA' AND NEW.trang_thai_diem != 'DA_KHOA'
        THEN RAISE(ABORT, 'Không thể mở khóa bảng điểm đã khóa.')
    END;
END;

CREATE TRIGGER IF NOT EXISTS trg_lhp_prevent_delete_locked_or_graded
BEFORE DELETE ON lop_hoc_phan
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN OLD.trang_thai_diem = 'DA_KHOA'
        THEN RAISE(ABORT, 'Không thể xóa lớp học phần đã khóa điểm.')
    END;
    SELECT CASE
        WHEN EXISTS (
            SELECT 1 FROM ket_qua_hoc_tap
            WHERE lop_hoc_phan_id = OLD.id
              AND (diem_cc_10 IS NOT NULL OR diem_gk_10 IS NOT NULL OR diem_ck_10 IS NOT NULL)
        )
        THEN RAISE(ABORT, 'Không thể xóa lớp học phần đã có điểm.')
    END;
END;

-- Bảo vệ ket_qua_hoc_tap (BRL-13, A-07)
CREATE TRIGGER IF NOT EXISTS trg_kq_immutable_identity
BEFORE UPDATE ON ket_qua_hoc_tap
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN OLD.lop_hoc_phan_id != NEW.lop_hoc_phan_id
          OR OLD.mon_hoc_id != NEW.mon_hoc_id
          OR OLD.hoc_ky_id != NEW.hoc_ky_id
          OR OLD.sinh_vien_id != NEW.sinh_vien_id
          OR OLD.nguon_ghi_danh != NEW.nguon_ghi_danh
        THEN RAISE(ABORT, 'Không được thay đổi định danh lần học.')
    END;
    SELECT CASE
        WHEN (OLD.diem_cc_10 IS NOT NULL AND NEW.diem_cc_10 IS NULL)
          OR (OLD.diem_gk_10 IS NOT NULL AND NEW.diem_gk_10 IS NULL)
          OR (OLD.diem_ck_10 IS NOT NULL AND NEW.diem_ck_10 IS NULL)
        THEN RAISE(ABORT, 'Không được xóa điểm đã nhập về trống.')
    END;
END;

CREATE TRIGGER IF NOT EXISTS trg_kq_prevent_delete_graded_or_locked
BEFORE DELETE ON ket_qua_hoc_tap
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN OLD.diem_cc_10 IS NOT NULL OR OLD.diem_gk_10 IS NOT NULL OR OLD.diem_ck_10 IS NOT NULL
        THEN RAISE(ABORT, 'Không thể xóa ghi danh đã có điểm.')
    END;
    SELECT CASE
        WHEN (SELECT trang_thai_diem FROM lop_hoc_phan WHERE id = OLD.lop_hoc_phan_id) = 'DA_KHOA'
        THEN RAISE(ABORT, 'Không thể xóa ghi danh của lớp học phần đã khóa.')
    END;
END;

-- Bảo vệ yêu cầu sửa điểm (BRL-19, BRL-20)
CREATE TRIGGER IF NOT EXISTS trg_ycsd_immutable
BEFORE UPDATE ON yeu_cau_sua_diem
FOR EACH ROW
BEGIN
    SELECT CASE
        WHEN OLD.ket_qua_id != NEW.ket_qua_id
          OR OLD.giang_vien_id != NEW.giang_vien_id
          OR IFNULL(OLD.new_diem_cc_10, -1) != IFNULL(NEW.new_diem_cc_10, -1)
          OR IFNULL(OLD.new_diem_gk_10, -1) != IFNULL(NEW.new_diem_gk_10, -1)
          OR IFNULL(OLD.new_diem_ck_10, -1) != IFNULL(NEW.new_diem_ck_10, -1)
          OR OLD.ly_do != NEW.ly_do
          OR OLD.ngay_tao != NEW.ngay_tao
        THEN RAISE(ABORT, 'Nội dung yêu cầu sửa điểm không thể chỉnh sửa sau khi gửi.')
    END;
    SELECT CASE
        WHEN OLD.trang_thai != 'CHO_DUYET'
        THEN RAISE(ABORT, 'Yêu cầu sửa điểm đã xử lý không thể thay đổi trạng thái.')
    END;
END;

-- Bảo vệ lịch sử và nhật ký: chỉ thêm, không sửa/xóa
CREATE TRIGGER IF NOT EXISTS trg_lssd_no_update
BEFORE UPDATE ON lich_su_sua_diem
BEGIN
    SELECT RAISE(ABORT, 'Không thể chỉnh sửa lịch sử thay đổi điểm.');
END;

CREATE TRIGGER IF NOT EXISTS trg_lssd_no_delete
BEFORE DELETE ON lich_su_sua_diem
BEGIN
    SELECT RAISE(ABORT, 'Không thể xóa lịch sử thay đổi điểm.');
END;

CREATE TRIGGER IF NOT EXISTS trg_nk_no_update
BEFORE UPDATE ON nhat_ky_he_thong
BEGIN
    SELECT RAISE(ABORT, 'Không thể chỉnh sửa nhật ký hệ thống.');
END;

CREATE TRIGGER IF NOT EXISTS trg_nk_no_delete
BEFORE DELETE ON nhat_ky_he_thong
BEGIN
    SELECT RAISE(ABORT, 'Không thể xóa nhật ký hệ thống.');
END;
