# Hệ thống quản lý học viên (Phiên bản v0)

Ứng dụng web quản lý học viên theo mô hình đào tạo tập trung giả lập, xây dựng bằng **Python 3.11+**, **Flask (Application Factory + Blueprint)**, **SQLite**, **Jinja2**, **HTML5/CSS3** (Material Design 3 sáng, hoạt động hoàn toàn offline) và **JavaScript thuần**.

> **Lưu ý:** Dự án chỉ sử dụng dữ liệu giả lập trên môi trường `localhost`. Không sử dụng thông tin cá nhân thật và không triển khai công khai.

---

## 1. Mục tiêu và phạm vi
- **Trong phạm vi (FR-01 – FR-39):**
  - Xác thực, đổi mật khẩu bắt buộc lần đầu / sau reset, khóa tạm 15 phút sau 5 lần đăng nhập sai, phiên hết hạn sau 30 phút không thao tác, thu hồi phiên khi vô hiệu hóa hoặc đặt lại mật khẩu.
  - Quản lý 6 danh mục: Khoa, Chuyên ngành, Khóa tuyển sinh, Lớp chuyên ngành, Môn học, Học kỳ (cố định HK1/HK2 mỗi năm).
  - Quản lý hồ sơ Học viên và Giảng viên (tạo tài khoản mặc định nguyên tử cùng giao dịch), quản lý tài khoản (khóa/mở, đặt lại mật khẩu), xem hồ sơ cá nhân chỉ đọc.
  - Mở lớp học phần (nhiều lớp chuyên ngành cùng khóa), ghi danh tự động học viên đang học, ghi danh học lại từ khóa trước cho môn không đạt đã khóa, xóa lớp học phần và xóa ghi danh đủ điều kiện.
  - Nhập/sửa điểm thành phần (CC 10%, GK 30%, CK 60%), tính ĐTK tự động, khóa điểm vĩnh viễn thủ công và tự động đến hạn (tự gán 0 cho điểm thiếu), quy trình gửi và duyệt/từ chối yêu cầu sửa điểm sau khóa, lịch sử thay đổi điểm và nhật ký nghiệp vụ.
  - Ba loại bảng điểm (Lớp học phần, Lớp chuyên ngành, Cá nhân) với ĐTB học kỳ, ĐTB tích lũy (làm tròn `HALF_UP` 2 chữ số), tín chỉ tích lũy, xếp loại và bảo vệ riêng tư (NFR-05).
- **Ngoài phạm vi (không triển khai):** Học phí, thời khóa biểu, phòng học, điểm danh, sinh viên tự đăng ký, phân bổ chuyên ngành, chương trình đào tạo, xét điều kiện tốt nghiệp tự động, chuyển lớp chuyên ngành, học cải thiện, bảng xếp hạng, dashboard biểu đồ nâng cao, Import/Export Excel/PDF, gửi email, phân cấp Admin.

---

## 2. Chức năng theo vai trò
- **Quản trị viên (`ADMIN`):** Quản lý toàn bộ danh mục, hồ sơ HV/GV, tài khoản, mở/xóa lớp học phần, ghi danh học lại, xóa ghi danh chưa có điểm, khóa điểm thủ công, duyệt/từ chối yêu cầu sửa điểm, tra cứu 3 loại bảng điểm, xem lịch sử điểm và nhật ký hệ thống. *Admin không nhập điểm trực tiếp.*
- **Giảng viên (`LECTURER`):** Xem hồ sơ cá nhân (chỉ đọc), xem danh sách lớp học phần phụ trách, nhập/sửa điểm trước hạn và trước khóa, gửi và theo dõi yêu cầu sửa điểm sau khóa, tra cứu 3 loại bảng điểm toàn học viện (không xem thông tin liên hệ cá nhân của học viên trong bảng điểm).
- **Học viên (`STUDENT`):** Xem hồ sơ cá nhân (chỉ đọc), xem danh sách lớp học phần đã ghi danh (gồm học lại), xem điểm đã công bố và bảng điểm cá nhân (ĐTB học kỳ, ĐTB tích lũy, tín chỉ, xếp loại), đổi mật khẩu.

---

## 3. Kiến trúc và cấu trúc thư mục
Ứng dụng tuân thủ kiến trúc phân lớp nghiêm ngặt:
`routes` (HTTP, CSRF, redirect/render) → `services` (xác thực actor, phân quyền cấp đối tượng, validation, giao dịch SQLite `BEGIN IMMEDIATE`) → `repositories` (truy vấn SQL tham số hóa) → `SQLite` (FK `ON`, index, generated columns, triggers).

```text
QUAN_LI_SINH_VIEN/
  app/
    __init__.py               # create_app(test_config)
    config.py                 # Cấu hình môi trường, session, timeout
    db.py                     # Kết nối SQLite, PRAGMA foreign_keys=ON, WAL, transaction
    errors.py                 # Lỗi domain (AppError) và trình xử lý 403/404/500/CSRF
    security.py               # Actor, bcrypt, session version, idle 30p, ép đổi mật khẩu
    time_utils.py             # Chuẩn hóa UTC / Asia/Ho_Chi_Minh
    validators.py             # Kiểm tra mã, tên, ngày sinh, điểm thành phần 0..10 (1 số lẻ)
    cli.py                    # Flask CLI: init-db, create-admin, seed-demo, lock-due, lock-worker, backup-db
    routes/                   # auth.py, main.py, admin.py, admin_catalog.py, admin_profiles.py, admin_courses.py, lecturer.py, student.py, reports.py, helpers.py
    services/                 # auth_service.py, account_service.py, catalog_service.py, profile_service.py, course_service.py, enrollment_service.py, grade_service.py, grade_request_service.py, report_service.py, audit_service.py, seed_service.py
    repositories/             # account_repository.py, catalog_repository.py, profile_repository.py, course_repository.py, enrollment_repository.py, grade_repository.py, grade_request_repository.py, report_repository.py, audit_repository.py
    templates/                # Jinja2 inheritance (base.html, macros.html, auth/, admin/, lecturer/, student/, reports/, errors/)
    static/                   # css/app.css, js/app.js (offline 100%, không CDN)
  database/schema.sql         # 15 bảng, index, generated columns và triggers
  scripts/                    # run_local.ps1, run_local.sh
  tests/                      # Kiểm thử tự động pytest (test_p01.py – test_p07.py)
  instance/                   # Chứa qlhv.db và backups/ (không commit)
  artifacts/                  # Chứa bản lưu đóng gói v0 (P08)
  run.py
  requirements.txt
  .env.example
  README.md
  TRACEABILITY.md
  TASK_PROGRESS.md
  PROMPT_LOG.md
```

---

## 4. Yêu cầu môi trường & Cài đặt

### Yêu cầu
- Python >= 3.11 (khuyến nghị Python 3.13)
- SQLite >= 3.35 (đi kèm Python chuẩn; đã kiểm thử với SQLite 3.53.4)

### Cài đặt trên Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### Cài đặt trên Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Thiết lập secret local (`.env`)
Mở file `.env` và đặt giá trị ngẫu nhiên cục bộ cho `SECRET_KEY`, kiểm tra:
- `DATABASE_PATH=instance/qlhv.db`
- `BACKUP_DIR=instance/backups`
- `DEMO_ADMIN_USERNAME=demo_admin`
- `DEMO_ADMIN_PASSWORD=<mật khẩu admin local của bạn>` (nếu để trống, CLI sẽ hỏi nhập ẩn).
- `SESSION_COOKIE_SECURE=0` (chỉ đặt `1` khi chạy sau HTTPS).

---

## 5. Khởi tạo dữ liệu và Khởi động ứng dụng

### Bước 1: Khởi tạo CSDL và dữ liệu giả lập mẫu
```bash
python -m flask --app run init-db
python -m flask --app run seed-demo
```
- `init-db`: chỉ khởi tạo schema nếu DB chưa có bảng, tuyệt đối không ghi đè dữ liệu đang có.
- `seed-demo`: tạo dữ liệu mẫu an toàn khi gọi lại nhiều lần (3 khoa, 4 chuyên ngành, 2 khóa tuyển sinh `K2025`/`K2026`, 6 lớp chuyên ngành, 4 giảng viên, 20 học viên, 4 môn học, 4 học kỳ, 6 lớp học phần gồm đã khóa/chưa khóa/học lại, điểm đủ/thiếu và yêu cầu sửa điểm mẫu).

### Bước 2: Chạy ứng dụng web và worker khóa điểm tự động (2 terminal)

**Terminal 1 — Chạy máy chủ web Flask:**
```bash
python -m flask --app run run --host 127.0.0.1 --port 5000
```
Truy cập ứng dụng tại: **http://127.0.0.1:5000**

**Terminal 2 — Chạy worker tự động khóa điểm đến hạn:**
```bash
python -m flask --app run lock-worker
```
- Worker tự động kiểm tra và bù khóa mọi lớp đã quá hạn khi mới khởi động, sau đó quét định kỳ (mặc định 30 giây, tối đa 60 giây).
- Có thể chạy khóa thủ công một lần bằng lệnh:
  ```bash
  python -m flask --app run lock-due
  ```
- **Lưu ý vận hành:** Nếu `lock-worker` không chạy, hệ thống vẫn **ngăn chặn ngay lập tức** mọi thao tác nhập/sửa điểm trực tiếp trên HTTP khi `now >= han_khoa_diem`; các lớp quá hạn sẽ được khóa và gán `0` ngay khi chạy `lock-due` hoặc bật lại `lock-worker`.
- **Launcher tiện lợi local:** Có thể chạy `.\scripts\run_local.ps1` (Windows) hoặc `./scripts/run_local.sh` (Linux/macOS) để tự khởi tạo và chạy cả web + worker.

### Dừng ứng dụng và Sao lưu CSDL
- **Dừng ứng dụng:** Nhấn `Ctrl + C` ở cả Terminal web và Terminal worker.
- **Sao lưu nóng CSDL (SQLite Backup API):**
  ```bash
  python -m flask --app run backup-db
  ```
  File sao lưu được tạo trong `instance/backups/qlhv_backup_YYYYMMDD_HHMMSS.db`.

---

## 6. Tài khoản giả lập và Đổi mật khẩu
| Vai trò | Tên đăng nhập | Mật khẩu mặc định | Ghi chú |
|---|---|---|---|
| Quản trị viên | `demo_admin` | Theo `DEMO_ADMIN_PASSWORD` hoặc nhập CLI | Tài khoản Admin duy nhất (D34) |
| Giảng viên | `GVDEMO01` .. `GVDEMO04` | Trùng mã GV (VD: `GVDEMO01`) | Bắt buộc đổi mật khẩu ở lần đăng nhập đầu tiên |
| Học viên | `HVDEMO01` .. `HVDEMO20` | Trùng mã HV (VD: `HVDEMO01`) | Bắt buộc đổi mật khẩu ở lần đăng nhập đầu tiên |

- **Cách đổi mật khẩu:** Ngay sau đăng nhập lần đầu (hoặc sau khi Admin đặt lại mật khẩu), hệ thống tự chuyển tới `/change-password`. Mật khẩu mới phải dài tối thiểu **8 ký tự**, khác mật khẩu cũ và khác tên đăng nhập. Người dùng vẫn có thể nhấn **Đăng xuất** khi đang ở màn hình bắt buộc đổi mật khẩu.

---

## 7. Các giả định kỹ thuật đã áp dụng (A-01 – A-08)
Các mục dưới đây là **mặc định kỹ thuật triển khai** cho những chi tiết chưa chốt (không làm thay đổi nghiệp vụ D01–D42):
- **A-01 (Múi giờ & hạn khóa):** Múi giờ nghiệp vụ là `Asia/Ho_Chi_Minh`, dữ liệu thời gian lưu UTC. Nếu chỉ cung cấp ngày hạn thì mốc khóa mặc định là `00:00` ngày kế tiếp giờ địa phương. Kiểm tra quá hạn ở mọi request nhập điểm bất kể trạng thái worker.
- **A-02 (Bảo mật tài khoản):** Băm `bcrypt`, khóa tạm 15 phút sau 5 lần đăng nhập sai, mật khẩu mới >= 8 ký tự và khác mã cũ / tên đăng nhập. Tài khoản Admin duy nhất khởi tạo qua biến môi trường hoặc CLI.
- **A-03 (Sửa điểm cũ thành đạt sau khi đã ghi danh học lại):** Hệ thống không tự xóa ghi danh/điểm học lại đã tạo mà giữ nguyên lịch sử và phát sinh cảnh báo rõ cho Admin xem xét; vẫn chặn ghi danh học lại mới nếu kết quả hiện tại đã đạt.
- **A-04/A-05 (Toàn vẹn mã & quan hệ):** Dùng `ON DELETE RESTRICT`; không đổi mã HV/GV sau tạo; chỉ sửa lớp nhập nhầm của học viên nếu chưa có ghi danh; mã tối đa 30 ký tự ASCII `[A-Za-z0-9_-]`, tên tối đa 150 ký tự Unicode; ngày sinh và giới tính học viên là bắt buộc.
- **A-06 (Tiếp nhận đầu năm & kỳ quá khứ):** Chặn thêm học viên mới vào lớp đã mở lớp học phần hoặc khi đã đến/qua ngày bắt đầu HK1 của khóa; không mở lớp học phần cho học kỳ đã kết thúc.
- **A-07 (Trạng thái & điểm đã nhập):** Không hoàn nguyên trạng thái `Đã tốt nghiệp` / `Thôi học` về `Đang học`; điểm thành phần đã nhập không xóa về trống (`NULL`); từ chối yêu cầu sửa điểm bắt buộc có lý do; cho phép gửi lại yêu cầu mới sau khi bị từ chối.
- **A-08 (Riêng tư & kiểm toán):** Chỉ SQLite local; bảng điểm không hiển thị thông tin liên hệ cá nhân (NFR-05); không ghi nhật ký đọc bảng điểm hay đăng nhập/đăng xuất (D42).
#   S M S _ v 0  
 