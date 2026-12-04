# Tiến độ triển khai hệ thống Quản lý học viên (v0)

| Giai đoạn | Mô tả | Trạng thái | Ghi chú |
|---|---|---|---|
| P01 | Nền tảng ứng dụng, schema SQLite, xác thực cơ bản, CLI & seed demo | COMPLETED | Đã hoàn thành, pytest 2/2 pass, CLI init-db/seed-demo/lock-due hoạt động |
| P02 | Xác thực, tài khoản, danh mục và hồ sơ | COMPLETED | Đã hoàn thành FR-01–15, FR-39, tests/test_p02.py (4/4 pass) |
| P03 | Lớp học phần, ghi danh, học lại | COMPLETED | Đã hoàn thành FR-16–22, BRL-07–13, tests/test_p03.py |
| P04 | Quản lý điểm, khóa điểm, yêu cầu sửa điểm | COMPLETED | Đã hoàn thành FR-23–31, tests/test_p04.py |
| P05 | Ba loại bảng điểm và tính ĐTB/tín chỉ | COMPLETED | Đã hoàn thành FR-32–37, tests/test_p05.py |
| P06 | Hoàn thiện giao diện Material Design 3 | COMPLETED | Đã hoàn thành UI MD3 offline, responsive, tests/test_p06.py |
| P07 | Tích hợp ứng dụng, dữ liệu giả lập, hướng dẫn khởi động | COMPLETED | Đã tích hợp đủ 39 FR, dữ liệu demo tổng hợp, launcher, README, TRACEABILITY, kiểm thử chạy thật trên 127.0.0.1:5000 |
| P08 | Lưu riêng phiên bản v0, README và PROMPT_LOG | COMPLETED | Đã hoàn thiện tài liệu (README, TRACEABILITY, PROMPT_LOG, TASK_PROGRESS), kiểm thử pytest 13/13 pass, chuẩn bị đóng gói artifacts/QLHV_v0.zip |

## Chi tiết P01 (đang triển khai)
- Tạo `.venv` và `requirements.txt` (Flask, Flask-WTF, bcrypt, python-dotenv, pytest).
- Tạo cấu trúc `app/` theo kiến trúc `routes -> services -> repositories -> sqlite3`.
- Thiết kế `database/schema.sql` đầy đủ bảng, khóa ngoại, index, trigger cho toàn bộ phạm vi v0.
- Triển khai `app/config.py`, `app/db.py`, `app/errors.py`, `app/security.py`, `app/cli.py`.
- Triển khai luồng đăng nhập, đăng xuất, đổi mật khẩu (FR-01, FR-02, FR-03) và trang chủ theo vai trò.
- Triển khai CLI `init-db`, `seed-demo`, `lock-due` cơ bản, `run.py`, `.env.example`, `.gitignore`, `README.md`, `TRACEABILITY.md`, `PROMPT_LOG.md`.

## Trạng thái lưu trữ v0 sau đóng gói (P08)
- Đã tạo `artifacts/QLHV_v0.zip` (112 tệp, 202,908 bytes, SHA-256: `17424dd34f2321e7313456d5834fd01fe5d954e8d77bc169592d614cd09c5f09`).
- Đã tạo `artifacts/V0_MANIFEST.md` ghi nhận phiên bản, ngày tạo, checksum SHA-256 và hướng dẫn giải nén/khởi động.
- Không có Git repository được khởi tạo nên không tạo commit/tag hay push.
