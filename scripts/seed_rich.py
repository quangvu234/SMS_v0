"""
Script tạo dữ liệu giả lập quy mô lớn, đa khóa (K2022–K2026), nhiều chuyên ngành và học phần
tham khảo chương trình đào tạo đại học Việt Nam.

Cách chạy:
    python scripts/seed_rich.py --reset
"""
from __future__ import annotations

import argparse
import os
import random
import sqlite3
import sys
from pathlib import Path

import bcrypt
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.config import Config
from app.db import init_db_schema, open_connection, transaction
from app.repositories import (
    account_repository,
    catalog_repository,
    course_repository,
    enrollment_repository,
    grade_repository,
    grade_request_repository,
    profile_repository,
)
from app.security import Actor, system_actor
from app.services import audit_service
from app.time_utils import local_date_end_to_utc_iso

HO_LIST = [
    "Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan",
    "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý",
]
TEN_DEM_NAM = ["Văn", "Minh", "Quốc", "Đức", "Hữu", "Anh", "Gia", "Tuấn"]
TEN_DEM_NU = ["Thị", "Ngọc", "Minh", "Thu", "Phương", "Thanh", "Khánh", "Hoài"]
TEN_NAM = ["An", "Bình", "Cường", "Dũng", "Đạt", "Hải", "Huy", "Khoa", "Long", "Nam", "Phong", "Quân", "Sơn", "Tài", "Thành", "Trung", "Việt"]
TEN_NU = ["Anh", "Chi", "Dung", "Hà", "Hạnh", "Hương", "Lan", "Linh", "Mai", "My", "Nga", "Nhi", "Phương", "Quỳnh", "Thảo", "Trang", "Vy"]
QUE_QUAN = ["Hà Nội", "Hải Phòng", "Nam Định", "Thái Bình", "Nghệ An", "Thanh Hóa", "Đà Nẵng", "Huế", "Quảng Nam", "TP. Hồ Chí Minh", "Cần Thơ", "Bình Dương"]


def fast_hash(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt(rounds=8)).decode("utf-8")


def make_full_name(rng: random.Random, gender: str) -> str:
    ho = rng.choice(HO_LIST)
    if gender == "Nam":
        return f"{ho} {rng.choice(TEN_DEM_NAM)} {rng.choice(TEN_NAM)}"
    return f"{ho} {rng.choice(TEN_DEM_NU)} {rng.choice(TEN_NU)}"


def remove_existing_db(db_path: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        target = Path(str(db_path) + suffix)
        if target.exists():
            target.unlink()


def build_rich_database(db_path: Path, schema_path: Path, admin_user: str, admin_pw: str) -> dict[str, int]:
    rng = random.Random(20261204)
    remove_existing_db(db_path)
    conn = open_connection(str(db_path))
    init_db_schema(conn, str(schema_path))

    now_iso = "2026-12-04T11:30:00Z"
    sys_actor = system_actor()

    with transaction(conn, immediate=True):
        # 1. Admin duy nhất
        admin_id = account_repository.create_account(
            conn,
            username=admin_user,
            password_hash=bcrypt.hashpw(admin_pw.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8"),
            role="ADMIN",
            sinh_vien_id=None,
            giang_vien_id=None,
            is_active=1,
            must_change_password=0,
            now_iso=now_iso,
        )
        admin_actor = Actor(
            account_id=admin_id,
            username=admin_user,
            role="ADMIN",
            kind="USER",
            display_name="Quản trị viên",
        )

        # 2. 4 Khoa
        khoa_defs = [
            ("CNTT", "Công nghệ thông tin"),
            ("KTQT", "Kinh tế và Quản trị kinh doanh"),
            ("TCNH", "Tài chính - Ngân hàng"),
            ("NN", "Ngoại ngữ"),
        ]
        khoa_ids: dict[str, int] = {}
        for ma, ten in khoa_defs:
            khoa_ids[ma] = catalog_repository.create_khoa(conn, ma, ten, now_iso)

        # 3. 9 Chuyên ngành
        cn_defs = [
            ("KTPM", "Kỹ thuật phần mềm", "CNTT"),
            ("ATTT", "An toàn thông tin", "CNTT"),
            ("CNTT", "Công nghệ thông tin", "CNTT"),
            ("QTKD", "Quản trị kinh doanh", "KTQT"),
            ("MKT", "Marketing", "KTQT"),
            ("LOG", "Logistics và Quản lý chuỗi cung ứng", "KTQT"),
            ("TCNH", "Tài chính - Ngân hàng", "TCNH"),
            ("KTKT", "Kế toán - Kiểm toán", "TCNH"),
            ("NNA", "Ngôn ngữ Anh thương mại", "NN"),
        ]
        cn_ids: dict[str, int] = {}
        cn_khoa: dict[str, str] = {}
        for ma, ten, mk in cn_defs:
            cn_ids[ma] = catalog_repository.create_chuyen_nganh(conn, ma, ten, khoa_ids[mk], now_iso)
            cn_khoa[ma] = mk

        # 4. 5 Khóa tuyển sinh (K2022..K2026)
        kts_defs = [
            ("K2022", "Khóa tuyển sinh 2022", 2022),
            ("K2023", "Khóa tuyển sinh 2023", 2023),
            ("K2024", "Khóa tuyển sinh 2024", 2024),
            ("K2025", "Khóa tuyển sinh 2025", 2025),
            ("K2026", "Khóa tuyển sinh 2026", 2026),
        ]
        kts_ids: dict[str, int] = {}
        for ma, ten, nam in kts_defs:
            kts_ids[ma] = catalog_repository.create_khoa_tuyen_sinh(conn, ma, ten, nam, now_iso)

        # 5. 45 Lớp chuyên ngành (9 chuyên ngành x 5 khóa)
        lop_ids: dict[tuple[str, str], int] = {}
        for ma_kts, _, nam in kts_defs:
            short_yr = str(nam)[-2:]
            for ma_cn, ten_cn, _ in cn_defs:
                ma_lop = f"D{short_yr}-{ma_cn}"
                ten_lop = f"Lớp {ma_kts} {ten_cn}"
                lop_ids[(ma_kts, ma_cn)] = catalog_repository.create_lop_chuyen_nganh(
                    conn, ma_lop, ten_lop, cn_ids[ma_cn], kts_ids[ma_kts], now_iso
                )

        # 6. 10 Học kỳ (2022-2023 HK1 -> 2026-2027 HK2)
        hk_defs = [
            (2022, 1, "2022-09-05", "2023-01-15", "2023-01-30"),
            (2022, 2, "2023-02-06", "2023-06-15", "2023-06-30"),
            (2023, 1, "2023-09-04", "2024-01-15", "2024-01-30"),
            (2023, 2, "2024-02-19", "2024-06-20", "2024-07-05"),
            (2024, 1, "2024-09-03", "2025-01-15", "2025-01-30"),
            (2024, 2, "2025-02-10", "2025-06-15", "2025-06-30"),
            (2025, 1, "2025-09-02", "2026-01-15", "2026-01-30"),
            (2025, 2, "2026-02-09", "2026-06-15", "2026-06-30"),
            (2026, 1, "2026-09-01", "2027-01-15", "2027-01-30"),  # Hiện tại (04/12/2026)
            (2026, 2, "2027-02-15", "2027-06-20", "2027-07-05"),  # Sắp tới
        ]
        hk_ids: dict[tuple[int, int], int] = {}
        hk_lock_iso: dict[tuple[int, int], str] = {}
        for nam, ky, bd, kt, han_date in hk_defs:
            han_utc = local_date_end_to_utc_iso(han_date)
            hk_ids[(nam, ky)] = catalog_repository.create_hoc_ky(
                conn, nam, ky, bd, kt, han_utc, now_iso
            )
            hk_lock_iso[(nam, ky)] = han_utc

        # 7. Danh mục môn học phong phú (57 học phần chuẩn ĐH Việt Nam)
        mon_defs = [
            # Đại cương (dùng chung)
            ("MLN101", "Triết học Mác - Lênin", 3),
            ("MLN102", "Kinh tế chính trị Mác - Lênin", 2),
            ("MLN103", "Chủ nghĩa xã hội khoa học", 2),
            ("HCM101", "Tư tưởng Hồ Chí Minh", 2),
            ("LSD101", "Lịch sử Đảng Cộng sản Việt Nam", 2),
            ("LAW101", "Pháp luật đại cương", 2),
            ("MAT101", "Giải tích 1", 3),
            ("MAT102", "Đại số tuyến tính", 3),
            ("MAT103", "Xác suất thống kê", 3),
            ("ENG101", "Tiếng Anh cơ bản 1", 3),
            ("ENG102", "Tiếng Anh cơ bản 2", 3),
            ("INF101", "Tin học ứng dụng", 2),
            ("SKL101", "Kỹ năng mềm và Khởi nghiệp", 3),
            ("RES201", "Phương pháp nghiên cứu khoa học", 2),
            ("INT490", "Thực tập tốt nghiệp tại doanh nghiệp", 4),
            # Cơ sở & chuyên ngành CNTT / KTPM / ATTT
            ("IT101", "Nhập môn Lập trình", 3),
            ("IT102", "Lập trình hướng đối tượng", 3),
            ("IT103", "Toán rời rạc", 3),
            ("IT201", "Cấu trúc dữ liệu và Giải thuật", 4),
            ("IT202", "Kiến trúc máy tính và Hệ điều hành", 3),
            ("IT203", "Hệ cơ sở dữ liệu", 3),
            ("IT204", "Mạng máy tính cơ bản", 3),
            ("SE301", "Nhập môn Kỹ thuật phần mềm", 3),
            ("SE302", "Phân tích và thiết kế hướng đối tượng", 3),
            ("SE303", "Phát triển ứng dụng Web", 3),
            ("SE304", "Kiến trúc và thiết kế phần mềm", 3),
            ("SE305", "Kiểm thử và đảm bảo chất lượng phần mềm", 3),
            ("SE401", "Quản lý dự án phần mềm", 3),
            ("SE402", "Điện toán đám mây", 3),
            ("IS301", "Cơ sở An toàn thông tin", 3),
            ("IS302", "Mật mã học ứng dụng", 3),
            ("IS303", "An ninh mạng", 3),
            ("IS304", "An toàn ứng dụng Web và CSDL", 3),
            ("IS401", "Kiểm thử xâm nhập", 3),
            ("IS402", "Pháp chứng số", 3),
            ("IT301", "Trí tuệ nhân tạo cơ bản", 3),
            ("IT302", "Phân tích thiết kế hệ thống thông tin", 3),
            ("IT401", "Phát triển ứng dụng di động", 3),
            ("IT499", "Đồ án tốt nghiệp Công nghệ thông tin", 10),
            # Kinh tế / QTKD / MKT / LOG / TCNH / KTKT
            ("ECO101", "Kinh tế vi mô", 3),
            ("ECO102", "Kinh tế vĩ mô", 3),
            ("BUS101", "Quản trị học", 3),
            ("ACC101", "Nguyên lý kế toán", 3),
            ("FIN101", "Lý thuyết Tài chính - Tiền tệ", 3),
            ("STA201", "Thống kê kinh doanh", 3),
            ("MKT201", "Marketing căn bản", 3),
            ("BUS301", "Quản trị chiến lược", 3),
            ("BUS302", "Quản trị nguồn nhân lực", 3),
            ("BUS303", "Quản trị vận hành", 3),
            ("MKT301", "Hành vi người tiêu dùng", 3),
            ("MKT302", "Digital Marketing", 3),
            ("LOG301", "Quản trị chuỗi cung ứng", 3),
            ("LOG302", "Giao nhận và Vận tải quốc tế", 3),
            ("FIN301", "Tài chính doanh nghiệp", 3),
            ("FIN302", "Nghiệp vụ Ngân hàng thương mại", 3),
            ("FIN303", "Thị trường chứng khoán", 3),
            ("ACC301", "Kế toán tài chính doanh nghiệp", 3),
            ("ACC302", "Kiểm toán căn bản", 3),
            ("ECO499", "Khóa luận tốt nghiệp Kinh tế - Tài chính", 10),
            # Ngôn ngữ Anh
            ("ENL101", "Ngữ âm - Âm vị học tiếng Anh", 3),
            ("ENL102", "Ngữ pháp tiếng Anh ứng dụng", 3),
            ("ENL201", "Đọc - Viết học thuật tiếng Anh", 3),
            ("ENL202", "Nghe - Nói tiếng Anh nâng cao", 3),
            ("ENL301", "Tiếng Anh thương mại", 3),
            ("ENL302", "Biên dịch Anh - Việt", 3),
            ("ENL303", "Phiên dịch chuyên ngành", 3),
            ("ENL401", "Giao tiếp kinh doanh quốc tế", 3),
            ("ENL499", "Khóa luận tốt nghiệp Ngôn ngữ Anh", 10),
        ]
        mon_ids: dict[str, int] = {}
        mon_credits: dict[str, int] = {}
        for ma, ten, tc in mon_defs:
            mon_ids[ma] = catalog_repository.create_mon_hoc(conn, ma, ten, tc, now_iso)
            mon_credits[ma] = tc

        # 8. 24 Giảng viên (6 GV mỗi khoa)
        gv_by_khoa: dict[str, list[tuple[int, str]]] = {k: [] for k in khoa_ids}
        hoc_vis = ["Thạc sĩ", "Tiến sĩ", "Tiến sĩ", "Phó Giáo sư"]
        gv_idx = 1
        for ma_khoa, khoa_id in khoa_ids.items():
            for _ in range(6):
                ma_gv = f"GV{gv_idx:03d}"
                gender = "Nam" if gv_idx % 2 == 1 else "Nữ"
                ho_ten = make_full_name(rng, gender)
                hoc_vi = rng.choice(hoc_vis)
                gv_id = profile_repository.create_giang_vien(
                    conn,
                    ma_gv=ma_gv,
                    ho_ten=ho_ten,
                    khoa_id=khoa_id,
                    email=f"{ma_gv.lower()}@example.invalid",
                    sdt=f"0902{gv_idx:06d}",
                    hoc_vi=hoc_vi,
                    now_iso=now_iso,
                )
                account_repository.create_account(
                    conn,
                    username=ma_gv,
                    password_hash=fast_hash(ma_gv),
                    role="LECTURER",
                    sinh_vien_id=None,
                    giang_vien_id=gv_id,
                    is_active=1,
                    must_change_password=1,
                    now_iso=now_iso,
                )
                gv_by_khoa[ma_khoa].append((gv_id, ma_gv))
                gv_idx += 1

        # 9. 270 Học viên (6 học viên/lớp x 45 lớp)
        sv_by_class: dict[tuple[str, str], list[dict[str, object]]] = {}
        sv_seq = 1
        for ma_kts, _, nam in kts_defs:
            short_yr = str(nam)[-2:]
            for idx_cn, (ma_cn, _, _) in enumerate(cn_defs):
                class_list: list[dict[str, object]] = []
                for pos in range(1, 7):
                    ma_sv = f"SV{short_yr}{idx_cn + 1:02d}{pos:02d}"
                    gender = "Nam" if (sv_seq + pos) % 2 == 1 else "Nữ"
                    ho_ten = make_full_name(rng, gender)
                    birth_year = nam - 18
                    dob = f"{birth_year}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"

                    if ma_kts == "K2022":
                        trang_thai = "THOI_HOC" if (idx_cn % 3 == 0 and pos == 6) else "DA_TOT_NGHIEP"
                    elif ma_kts in ("K2023", "K2024") and idx_cn == 0 and pos == 6:
                        trang_thai = "THOI_HOC"
                    else:
                        trang_thai = "DANG_HOC"

                    sv_id = profile_repository.create_sinh_vien(
                        conn,
                        ma_sv=ma_sv,
                        ho_ten=ho_ten,
                        ngay_sinh=dob,
                        gioi_tinh=gender,
                        email=f"{ma_sv.lower()}@example.invalid",
                        sdt=f"0913{sv_seq:06d}",
                        que_quan=rng.choice(QUE_QUAN),
                        lop_cn_id=lop_ids[(ma_kts, ma_cn)],
                        trang_thai=trang_thai,
                        now_iso=now_iso,
                    )
                    account_repository.create_account(
                        conn,
                        username=ma_sv,
                        password_hash=fast_hash(ma_sv),
                        role="STUDENT",
                        sinh_vien_id=sv_id,
                        giang_vien_id=None,
                        is_active=1,
                        must_change_password=1,
                        now_iso=now_iso,
                    )
                    class_list.append(
                        {"id": sv_id, "ma_sv": ma_sv, "trang_thai": trang_thai, "pos": pos}
                    )
                    sv_seq += 1
                sv_by_class[(ma_kts, ma_cn)] = class_list

        # 10. Lộ trình học phần theo từng kỳ học (1..8) cho từng chuyên ngành
        # Mỗi kỳ có 4-5 học phần -> sau 8 kỳ đạt ~123-128 tín chỉ!
        tracks: dict[str, dict[int, list[str]]] = {
            "KTPM": {
                1: ["MLN101", "MAT101", "MAT102", "ENG101", "IT101"],
                2: ["MLN102", "LAW101", "MAT103", "ENG102", "IT102"],
                3: ["MLN103", "IT103", "IT201", "IT202", "IT203"],
                4: ["HCM101", "IT204", "SE301", "SE302", "IS301"],
                5: ["LSD101", "SE303", "SE304", "IT302", "IT301"],
                6: ["SE305", "SE401", "IS304", "IT401", "RES201"],
                7: ["SE402", "INF101", "IS303", "MKT201", "SKL101"],
                8: ["INT490", "IT499", "BUS101"],
            },
            "ATTT": {
                1: ["MLN101", "MAT101", "MAT102", "ENG101", "IT101"],
                2: ["MLN102", "LAW101", "MAT103", "ENG102", "IT102"],
                3: ["MLN103", "IT103", "IT201", "IT202", "IT203"],
                4: ["HCM101", "IT204", "IS301", "IS302", "SE301"],
                5: ["LSD101", "IS303", "IS304", "SE303", "IT302"],
                6: ["IS401", "IS402", "SE305", "SE401", "RES201"],
                7: ["SE402", "IT301", "INF101", "IT401", "SKL101"],
                8: ["INT490", "IT499", "BUS101"],
            },
            "CNTT": {
                1: ["MLN101", "MAT101", "MAT102", "ENG101", "IT101"],
                2: ["MLN102", "LAW101", "MAT103", "ENG102", "IT102"],
                3: ["MLN103", "IT103", "IT201", "IT202", "IT203"],
                4: ["HCM101", "IT204", "IT302", "SE301", "IS301"],
                5: ["LSD101", "SE303", "IT301", "SE302", "IS303"],
                6: ["IT401", "SE305", "SE402", "IS304", "RES201"],
                7: ["SE401", "SE304", "INF101", "MKT201", "SKL101"],
                8: ["INT490", "IT499", "BUS101"],
            },
            "QTKD": {
                1: ["MLN101", "MAT101", "ENG101", "INF101", "ECO101"],
                2: ["MLN102", "LAW101", "ENG102", "ECO102", "BUS101"],
                3: ["MLN103", "MAT103", "ACC101", "FIN101", "STA201"],
                4: ["HCM101", "MKT201", "BUS301", "BUS302", "FIN301"],
                5: ["LSD101", "BUS303", "MKT301", "LOG301", "ACC301"],
                6: ["MKT302", "LOG302", "FIN303", "ENL301", "RES201"],
                7: ["FIN302", "ACC302", "ENL401", "IT302", "SKL101"],
                8: ["INT490", "ECO499", "SE401"],
            },
            "MKT": {
                1: ["MLN101", "MAT101", "ENG101", "INF101", "ECO101"],
                2: ["MLN102", "LAW101", "ENG102", "ECO102", "BUS101"],
                3: ["MLN103", "MAT103", "ACC101", "MKT201", "STA201"],
                4: ["HCM101", "MKT301", "MKT302", "BUS301", "FIN101"],
                5: ["LSD101", "BUS302", "LOG301", "FIN301", "ENL301"],
                6: ["BUS303", "ENL401", "FIN303", "SE303", "RES201"],
                7: ["LOG302", "ACC301", "IT301", "SE401", "SKL101"],
                8: ["INT490", "ECO499", "FIN302"],
            },
            "LOG": {
                1: ["MLN101", "MAT101", "ENG101", "INF101", "ECO101"],
                2: ["MLN102", "LAW101", "ENG102", "ECO102", "BUS101"],
                3: ["MLN103", "MAT103", "ACC101", "STA201", "FIN101"],
                4: ["HCM101", "LOG301", "LOG302", "MKT201", "BUS303"],
                5: ["LSD101", "BUS301", "BUS302", "FIN301", "ENL301"],
                6: ["ENL401", "ACC301", "FIN302", "IT302", "RES201"],
                7: ["MKT301", "FIN303", "ACC302", "SE401", "SKL101"],
                8: ["INT490", "ECO499", "MKT302"],
            },
            "TCNH": {
                1: ["MLN101", "MAT101", "ENG101", "INF101", "ECO101"],
                2: ["MLN102", "LAW101", "ENG102", "ECO102", "ACC101"],
                3: ["MLN103", "MAT103", "FIN101", "STA201", "BUS101"],
                4: ["HCM101", "FIN301", "FIN302", "MKT201", "ACC301"],
                5: ["LSD101", "FIN303", "ACC302", "BUS301", "ENL301"],
                6: ["BUS302", "BUS303", "LOG301", "ENL401", "RES201"],
                7: ["MKT301", "LOG302", "IS301", "IT302", "SKL101"],
                8: ["INT490", "ECO499", "MKT302"],
            },
            "KTKT": {
                1: ["MLN101", "MAT101", "ENG101", "INF101", "ECO101"],
                2: ["MLN102", "LAW101", "ENG102", "ECO102", "ACC101"],
                3: ["MLN103", "MAT103", "FIN101", "STA201", "BUS101"],
                4: ["HCM101", "ACC301", "ACC302", "FIN301", "MKT201"],
                5: ["LSD101", "FIN302", "FIN303", "BUS301", "ENL301"],
                6: ["BUS302", "BUS303", "LOG301", "ENL401", "RES201"],
                7: ["LOG302", "MKT301", "IT302", "IS301", "SKL101"],
                8: ["INT490", "ECO499", "MKT302"],
            },
            "NNA": {
                1: ["MLN101", "LAW101", "INF101", "ENL101", "ENL102"],
                2: ["MLN102", "ECO101", "BUS101", "ENL201", "ENL202"],
                3: ["MLN103", "ECO102", "MKT201", "ENL301", "ENL302"],
                4: ["HCM101", "FIN101", "ENL303", "ENL401", "ACC101"],
                5: ["LSD101", "BUS301", "BUS302", "LOG302", "MKT301"],
                6: ["MKT302", "LOG301", "FIN301", "SE401", "RES201"],
                7: ["BUS303", "FIN303", "ENG101", "ENG102", "SKL101"],
                8: ["INT490", "ENL499", "IT302"],
            },
        }

        # Đảm bảo tính tới 2026-2027 HK1 (semester_index tối đa theo từng khóa)
        # K2022: kỳ 1..8 (2022-23 HK1 .. 2025-26 HK2)
        # K2023: kỳ 1..7 (2023-24 HK1 .. 2026-27 HK1)
        # K2024: kỳ 1..5 (2024-25 HK1 .. 2026-27 HK1)
        # K2025: kỳ 1..3 (2025-26 HK1 .. 2026-27 HK1)
        # K2026: kỳ 1    (2026-27 HK1)
        cohort_semesters: dict[str, list[tuple[int, tuple[int, int]]]] = {
            "K2022": [
                (1, (2022, 1)), (2, (2022, 2)),
                (3, (2023, 1)), (4, (2023, 2)),
                (5, (2024, 1)), (6, (2024, 2)),
                (7, (2025, 1)), (8, (2025, 2)),
            ],
            "K2023": [
                (1, (2023, 1)), (2, (2023, 2)),
                (3, (2024, 1)), (4, (2024, 2)),
                (5, (2025, 1)), (6, (2025, 2)),
                (7, (2026, 1)),
            ],
            "K2024": [
                (1, (2024, 1)), (2, (2024, 2)),
                (3, (2025, 1)), (4, (2025, 2)),
                (5, (2026, 1)),
            ],
            "K2025": [
                (1, (2025, 1)), (2, (2025, 2)),
                (3, (2026, 1)),
            ],
            "K2026": [
                (1, (2026, 1)),
            ],
        }

        lhp_count = 0
        kq_count = 0
        retake_targets: dict[tuple[str, str], list[tuple[int, int]]] = {}
        # Theo dõi các môn bị trượt ở kỳ cũ để ghi danh học lại vào LHP cùng môn của khóa sau!
        # failed_pool[(ma_mon, sv_cohort_year)] -> list[(sv_id, ma_sv)]
        failed_pool: dict[tuple[str, int], list[tuple[int, str]]] = {}
        sample_locked_kq_ids: list[tuple[int, int, str, str]] = []

        # Để ghép lớp thực tế: nhóm các chuyên ngành cùng khoa hoặc mở LHP theo (khóa, học kỳ, môn)
        # Gom các lớp của cùng (ma_kts, sem_no, hk_key, ma_mon) vào 1 LHP ghép (D03, D31)!
        for ma_kts, _, nam_kts in kts_defs:
            short_yr = str(nam_kts)[-2:]
            for sem_no, hk_key in cohort_semesters[ma_kts]:
                is_past_semester = hk_key != (2026, 1)
                mon_to_cns: dict[str, list[str]] = {}
                for ma_cn, _, _ in cn_defs:
                    for ma_mon in tracks[ma_cn][sem_no]:
                        mon_to_cns.setdefault(ma_mon, []).append(ma_cn)

                for ma_mon, cn_list in mon_to_cns.items():
                    # Chọn giảng viên phù hợp khoa của chuyên ngành đầu tiên
                    primary_khoa = cn_khoa[cn_list[0]]
                    gv_id, ma_gv = rng.choice(gv_by_khoa[primary_khoa])
                    hk_id = hk_ids[hk_key]
                    mon_id = mon_ids[ma_mon]

                    # Tạo mã LHP duy nhất
                    tag = "CHUNG" if len(cn_list) > 1 else cn_list[0]
                    ma_lhp = f"LHP{short_yr}-HK{hk_key[1]}-{str(hk_key[0])[-2:]}-{ma_mon}-{tag}"
                    if course_repository.get_by_code(conn, ma_lhp) is not None:
                        ma_lhp = f"{ma_lhp}-{lhp_count + 1}"

                    lhp_id = course_repository.create_lop_hoc_phan(
                        conn,
                        ma_lhp=ma_lhp,
                        mon_hoc_id=mon_id,
                        hoc_ky_id=hk_id,
                        giang_vien_id=gv_id,
                        khoa_ts_id=kts_ids[ma_kts],
                        so_tin_chi_snapshot=mon_credits[ma_mon],
                        now_iso=now_iso,
                    )
                    lhp_count += 1

                    for ma_cn in cn_list:
                        course_repository.attach_lop_cn(conn, lhp_id, lop_ids[(ma_kts, ma_cn)])

                    # Ghi danh học viên của các lớp chuyên ngành tham gia
                    for ma_cn in cn_list:
                        for sv in sv_by_class[(ma_kts, ma_cn)]:
                            # Nếu học viên thôi học ở K2022/2023/2024 thì dừng ghi danh từ kỳ 5 trở đi
                            if sv["trang_thai"] == "THOI_HOC" and sem_no >= 5:
                                continue
                            sv_id = int(sv["id"])  # type: ignore[arg-type]
                            # Kiểm tra không trùng môn/kỳ
                            if (
                                enrollment_repository.get_by_student_subject_semester(
                                    conn, sv_id, mon_id, hk_id
                                )
                                is not None
                            ):
                                continue

                            kq_id = enrollment_repository.create_enrollment(
                                conn,
                                lop_hoc_phan_id=lhp_id,
                                mon_hoc_id=mon_id,
                                hoc_ky_id=hk_id,
                                sinh_vien_id=sv_id,
                                nguon_ghi_danh="AUTO",
                                now_iso=now_iso,
                            )
                            kq_count += 1

                            # Sinh điểm đầy đủ 3 thành phần cho TẤT CẢ học viên tính đến hiện tại!
                            # Một tỷ lệ nhỏ (~4%) ở các kỳ trước có điểm dưới 5 để tạo kịch bản học lại thực tế
                            should_fail = (
                                is_past_semester
                                and sem_no <= 4
                                and sv["trang_thai"] == "DANG_HOC"
                                and int(sv["pos"]) == 5  # type: ignore[arg-type]
                                and ma_mon in ("MAT101", "IT102", "ACC101", "ENL102")
                            )
                            if should_fail:
                                cc = rng.choice([40, 45, 50])
                                gk = rng.choice([35, 40, 45])
                                ck = rng.choice([30, 35, 40, 45])
                                failed_pool.setdefault((ma_mon, nam_kts), []).append(
                                    (sv_id, str(sv["ma_sv"]))
                                )
                            else:
                                # Sinh điểm thực tế theo năng lực học viên
                                base = 68 + (int(sv["pos"]) % 4) * 5  # type: ignore[arg-type]
                                cc = min(100, max(50, base + rng.randint(-5, 20)))
                                gk = min(100, max(50, base + rng.randint(-10, 18)))
                                ck = min(100, max(50, base + rng.randint(-12, 18)))

                            grade_repository.update_scores(
                                conn, kq_id, diem_cc_10=cc, diem_gk_10=gk, diem_ck_10=ck, now_iso=now_iso
                            )
                            grade_repository.insert_grade_history(
                                conn,
                                ket_qua_id=kq_id,
                                yeu_cau_id=None,
                                actor_account_id=None,
                                actor_username_snapshot=ma_gv,
                                actor_kind="USER",
                                old_diem_cc_10=None,
                                old_diem_gk_10=None,
                                old_diem_ck_10=None,
                                new_diem_cc_10=cc,
                                new_diem_gk_10=gk,
                                new_diem_ck_10=ck,
                                nguon_thay_doi="NHAP_DIEM",
                                ghi_chu=f"Nhập điểm đầy đủ LHP {ma_lhp}.",
                                created_at=now_iso,
                            )
                            if is_past_semester and len(sample_locked_kq_ids) < 3:
                                sample_locked_kq_ids.append((kq_id, gv_id, ma_gv, ma_lhp))

                    # Ghi danh học lại (RETAKE) vào LHP khóa sau ở 2026-2027 HK1 hoặc 2025-2026 HK1/HK2 cho các HV trượt trước đó!
                    for prev_year in list(range(2022, nam_kts)):
                        candidates = failed_pool.get((ma_mon, prev_year), [])
                        remaining: list[tuple[int, str]] = []
                        for sv_id, ma_sv in candidates:
                            if (
                                enrollment_repository.get_by_student_subject_semester(
                                    conn, sv_id, mon_id, hk_id
                                )
                                is not None
                            ):
                                remaining.append((sv_id, ma_sv))
                                continue
                            kq_retake = enrollment_repository.create_enrollment(
                                conn,
                                lop_hoc_phan_id=lhp_id,
                                mon_hoc_id=mon_id,
                                hoc_ky_id=hk_id,
                                sinh_vien_id=sv_id,
                                nguon_ghi_danh="RETAKE",
                                now_iso=now_iso,
                            )
                            kq_count += 1
                            # Học lại đạt điểm khá/tốt và có đầy đủ điểm
                            r_cc = rng.choice([75, 80, 85])
                            r_gk = rng.choice([70, 75, 80])
                            r_ck = rng.choice([70, 75, 80, 85])
                            grade_repository.update_scores(
                                conn, kq_retake, diem_cc_10=r_cc, diem_gk_10=r_gk, diem_ck_10=r_ck, now_iso=now_iso
                            )
                            grade_repository.insert_grade_history(
                                conn,
                                ket_qua_id=kq_retake,
                                yeu_cau_id=None,
                                actor_account_id=None,
                                actor_username_snapshot=ma_gv,
                                actor_kind="USER",
                                old_diem_cc_10=None,
                                old_diem_gk_10=None,
                                old_diem_ck_10=None,
                                new_diem_cc_10=r_cc,
                                new_diem_gk_10=r_gk,
                                new_diem_ck_10=r_ck,
                                nguon_thay_doi="NHAP_DIEM",
                                ghi_chu=f"Nhập điểm học lại LHP {ma_lhp}.",
                                created_at=now_iso,
                            )
                        failed_pool[(ma_mon, prev_year)] = remaining

                    if is_past_semester:
                        course_repository.mark_locked(
                            conn, lhp_id, ngay_khoa=hk_lock_iso[hk_key], nguon_khoa="TU_DONG"
                        )

        # 11. Một số yêu cầu sửa điểm mẫu (1 chờ duyệt, 1 đã duyệt, 1 từ chối)
        if len(sample_locked_kq_ids) >= 2:
            kq1, gv1, _, ma_lhp1 = sample_locked_kq_ids[0]
            grade_request_repository.create_request(
                conn,
                ket_qua_id=kq1,
                giang_vien_id=gv1,
                new_diem_cc_10=None,
                new_diem_gk_10=85,
                new_diem_ck_10=None,
                ly_do=f"Điều chỉnh điểm giữa kỳ theo biên bản chấm lại {ma_lhp1}.",
                now_iso=now_iso,
            )
            kq2, gv2, _, ma_lhp2 = sample_locked_kq_ids[1]
            r2 = grade_request_repository.create_request(
                conn,
                ket_qua_id=kq2,
                giang_vien_id=gv2,
                new_diem_cc_10=None,
                new_diem_gk_10=None,
                new_diem_ck_10=90,
                ly_do=f"Đề nghị phúc khảo bài thi cuối kỳ {ma_lhp2}.",
                now_iso=now_iso,
            )
            grade_request_repository.resolve_request(
                conn,
                r2,
                trang_thai="TU_CHOI",
                admin_duyet_id=admin_id,
                ghi_chu_duyet="Kết quả chấm phúc khảo giữ nguyên điểm gốc.",
                ngay_duyet=now_iso,
            )

        audit_service.record_event(
            conn,
            admin_actor,
            action="KHOI_TAO_DU_LIEU_MO_RONG",
            target_type="HE_THONG",
            target_id=None,
            target_code="RICH_DATA",
            detail=f"Khởi tạo bộ dữ liệu lớn 5 khóa (K2022–K2026), {len(cn_defs)} chuyên ngành, {len(mon_defs)} môn học, {sv_seq - 1} học viên, {lhp_count} LHP, {kq_count} kết quả có đủ điểm.",
        )

    summary = {
        "khoa": len(khoa_defs),
        "chuyen_nganh": len(cn_defs),
        "khoa_tuyen_sinh": len(kts_defs),
        "lop_chuyen_nganh": len(lop_ids),
        "hoc_ky": len(hk_defs),
        "mon_hoc": len(mon_defs),
        "giang_vien": gv_idx - 1,
        "sinh_vien": sv_seq - 1,
        "lop_hoc_phan": lhp_count,
        "ket_qua_hoc_tap": kq_count,
    }
    conn.close()
    return summary


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Xóa CSDL hiện tại và tạo dữ liệu giả lập phong phú 5 khóa.")
    parser.add_argument("--reset", action="store_true", help="Xác nhận xóa toàn bộ dữ liệu hiện tại trong instance DB.")
    args = parser.parse_args()
    if not args.reset:
        print("Vui lòng truyền cờ --reset để xác nhận xóa dữ liệu cũ và tạo bộ dữ liệu mới.")
        sys.exit(1)

    db_path = Path(os.getenv("DATABASE_PATH", Config.DATABASE_PATH))
    schema_path = Path(Config.SCHEMA_PATH)
    admin_user = os.getenv("DEMO_ADMIN_USERNAME", Config.DEMO_ADMIN_USERNAME)
    admin_pw = os.getenv("DEMO_ADMIN_PASSWORD") or "AdminDemo@2026"

    stats = build_rich_database(db_path, schema_path, admin_user, admin_pw)
    print("Đã tái tạo dữ liệu phong phú thành công tại:", db_path)
    for k, v in stats.items():
        print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()
