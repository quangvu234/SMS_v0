# Nhật ký Prompt và Sinh mã nguồn (PROMPT_LOG)

Ghi nhận quá trình thực hiện tuần tự từ P01 đến P08 cho Hệ thống quản lý học viên (v0). Không chứa mật khẩu thật hay bí mật sản xuất.

---

## Mục 1 — P01 (Nền tảng ứng dụng, schema SQLite, xác thực cơ bản, CLI & seed demo)
- **Thời điểm thực tế:** 2026-12-04 16:55 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P01.md` (Prompt 01 — Sinh mã nguồn phiên bản v0 từ mô tả chức năng đầy đủ: mục tiêu phạm vi, công nghệ Flask + sqlite3 + Jinja2 + CSS/JS thuần, D01–D42, BRL-01–26, FR-01–39, NFR-01–11, A-01–08).
- **Phản hồi thực tế của AI:** Đã tạo cấu trúc dự án theo kiến trúc phân lớp nghiêm ngặt `routes -> services -> repositories -> sqlite3`, khởi tạo môi trường `.venv`, thiết kế đầy đủ schema `database/schema.sql` kèm generated columns và triggers bảo vệ toàn vẹn, triển khai xác thực (FR-01, FR-02, FR-03), giao diện nền Material Design 3 offline, bộ lệnh CLI (`init-db`, `create-admin`, `seed-demo`, `lock-due`, `lock-worker`, `backup-db`) và kiểm thử tự động `tests/test_p01.py`.
- **File / hàm / phần mã được sử dụng:**
  - `database/schema.sql`: 15 bảng (`khoa`, `chuyen_nganh`, `khoa_tuyen_sinh`, `lop_chuyen_nganh`, `sinh_vien`, `giang_vien`, `mon_hoc`, `hoc_ky`, `lop_hoc_phan`, `lop_hp_lop_cn`, `ket_qua_hoc_tap`, `tai_khoan`, `yeu_cau_sua_diem`, `lich_su_sua_diem`, `nhat_ky_he_thong`), indexes và triggers.
  - `app/__init__.py` (`create_app`), `app/config.py` (`Config`), `app/db.py` (`open_connection`, `get_db`, `transaction`, `init_db_schema`), `app/errors.py`, `app/security.py` (`Actor`, `hash_password`, `verify_password`, `register_security_hooks`), `app/time_utils.py`, `app/validators.py`, `app/cli.py`.
  - `app/repositories/`: `account_repository.py`, `audit_repository.py`, `catalog_repository.py`, `profile_repository.py`, `course_repository.py`, `enrollment_repository.py`, `grade_repository.py`, `grade_request_repository.py`, `report_repository.py`.
  - `app/services/`: `auth_service.py` (`authenticate`, `change_password`), `audit_service.py`, `grade_service.py` (`lock_due_courses`), `seed_service.py` (`ensure_admin_account`, `seed_demo_data`).
  - `app/routes/`: `auth.py`, `main.py`, các blueprint khung `admin.py`, `lecturer.py`, `student.py`, `reports.py`.
  - `app/templates/`, `app/static/css/app.css`, `app/static/js/app.js`, `run.py`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md`, `TRACEABILITY.md`, `TASK_PROGRESS.md`, `tests/test_p01.py`.
- **Phần sửa thủ công nếu có:** Không có (bổ sung fallback múi giờ `+07:00` và gói `tzdata` cho Windows).
- **Công việc còn thiếu sau P01:** Tiếp tục triển khai P02–P08 (quản lý tài khoản, danh mục, hồ sơ, lớp học phần, ghi danh/học lại, nhập/khóa/sửa điểm, bảng điểm, hoàn thiện UI và đóng gói v0).

---

## Mục 2 — P02 (Xác thực, tài khoản, danh mục và hồ sơ)
- **Thời điểm thực tế:** 2026-12-04 17:04 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P02.md` (Prompt 02 — Hoàn thiện xác thực, tài khoản, danh mục và hồ sơ: FR-01–15, bảo mật, nhật ký nghiệp vụ).
- **Phản hồi thực tế của AI:** Đã hoàn thiện quản lý tài khoản (khóa/mở khóa, đặt lại mật khẩu về mặc định, thu hồi phiên qua `session_version`, bảo vệ tài khoản Admin duy nhất), quản lý đầy đủ 6 danh mục (Khoa, Chuyên ngành, Khóa tuyển sinh, Lớp chuyên ngành, Môn học, Học kỳ) kèm ràng buộc tham chiếu/không gia hạn/giữ snapshot tín chỉ, quản lý hồ sơ Học viên và Giảng viên (tạo hồ sơ + tài khoản nguyên tử, kiểm tra hạn trước HK1, xóa bảo toàn audit, xem hồ sơ cá nhân chỉ đọc FR-15), và trang xem Nhật ký hệ thống cho Admin (FR-39).
- **File / hàm / phần mã được sử dụng:**
  - `app/repositories/catalog_repository.py`, `app/repositories/profile_repository.py`
  - `app/services/account_service.py` (`list_accounts`, `set_account_active`, `reset_password_to_default`)
  - `app/services/catalog_service.py` (CRUD `khoa`, `chuyen_nganh`, `khoa_tuyen_sinh`, `lop_chuyen_nganh`, `mon_hoc`, `hoc_ky`)
  - `app/services/profile_service.py` (`create_student`, `update_student`, `delete_student`, `create_lecturer`, `update_lecturer`, `delete_lecturer`, `get_own_profile`)
  - `app/routes/admin.py`, `app/routes/admin_catalog.py`, `app/routes/admin_profiles.py`, `app/routes/main.py`, `app/routes/helpers.py`
  - `app/templates/profile.html`, `app/templates/admin/accounts/list.html`, `app/templates/admin/audit_logs.html`, `app/templates/admin/catalog/*.html`, `app/templates/admin/profiles/*.html`, `app/templates/base.html`
  - `tests/test_p02.py`
- **Phần sửa thủ công nếu có:** Không có.
- **Công việc còn thiếu sau P02:** Tiếp tục triển khai P03–P08 (lớp học phần, ghi danh/học lại, nhập/khóa/sửa điểm, bảng điểm, hoàn thiện UI và đóng gói v0).

---

## Mục 3 — P03 (Lớp học phần, tự ghi danh và học lại)
- **Thời điểm thực tế:** 2026-12-04 17:12 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P03.md` (Prompt 03 — Lớp học phần, tự ghi danh và học lại: FR-16–22, BRL-07–13).
- **Phản hồi thực tế của AI:** Đã triển khai tạo lớp học phần nguyên tử kèm tự động ghi danh học viên đang học cùng khóa, sao chép tín chỉ snapshot, kiểm tra xung đột trùng môn/kỳ hoặc đã đạt môn (rollback toàn bộ nếu có xung đột), ghi danh học lại có kiểm tra đủ điều kiện và giải thích lý do từ chối, xóa LHP và xóa ghi danh khi chưa có điểm và chưa khóa, cùng giao diện theo phân quyền cho Admin, Giảng viên (lớp phụ trách) và Học viên (lớp của tôi).
- **File / hàm / phần mã được sử dụng:**
  - `app/repositories/course_repository.py`, `app/repositories/enrollment_repository.py`
  - `app/services/course_service.py` (`create_course`, `delete_course`, `list_courses`, `list_student_courses`, `get_course_detail`)
  - `app/services/enrollment_service.py` (`diagnose_retake_eligibility`, `get_retake_candidates_page`, `enroll_retake`, `delete_enrollment`)
  - `app/routes/admin_courses.py`, `app/routes/lecturer.py`, `app/routes/student.py`
  - `app/templates/admin/courses/*.html`, `app/templates/lecturer/courses_list.html`, `app/templates/lecturer/course_detail.html`, `app/templates/student/courses_list.html`
  - `tests/test_p03.py`
- **Phần sửa thủ công nếu có:** Sửa thứ tự tham số SQL trong `enrollment_repository.list_eligible_retake_candidates`.
- **Công việc còn thiếu sau P03:** Tiếp tục triển khai P04–P08 (nhập điểm, khóa điểm, yêu cầu sửa điểm, bảng điểm & ĐTB, hoàn thiện UI và đóng gói v0).

---

## Mục 4 — P04 (Nhập điểm, khóa điểm tự động, yêu cầu sửa điểm và kiểm toán)
- **Thời điểm thực tế:** 2026-12-04 17:20 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P04.md` (Prompt 04 — Nhập điểm, khóa điểm tự động, yêu cầu sửa điểm và kiểm toán: FR-23–31, FR-38–39).
- **Phản hồi thực tế của AI:** Đã triển khai nhập/sửa điểm thành phần theo bảng lớp cho Giảng viên phụ trách (kiểm tra hạn khóa thực tế, validation toàn bộ lô trước commit, không xóa điểm đã nhập về trống, ghi lịch sử khi có thay đổi), khóa điểm vĩnh viễn thủ công (Admin) và tự động (`lock-due` / `lock-worker` idempotent), quy trình gửi và duyệt/từ chối yêu cầu sửa điểm sau khóa (kiểm tra 1 pending/kết quả, từ chối bắt buộc lý do, cảnh báo A-03 khi điểm cũ chuyển sang đạt sau khi đã học lại), và màn hình lịch sử thay đổi điểm cho Admin.
- **File / hàm / phần mã được sử dụng:**
  - `app/repositories/grade_repository.py`, `app/repositories/grade_request_repository.py`
  - `app/services/grade_service.py` (`save_course_grades`, `lock_course`, `lock_due_courses`, `list_grade_history`)
  - `app/services/grade_request_service.py` (`submit_request`, `approve_request`, `reject_request`, `list_requests`, `get_request_submission_context`)
  - `app/routes/lecturer.py`, `app/routes/admin.py`, `app/routes/admin_courses.py`
  - `app/templates/lecturer/course_detail.html`, `app/templates/lecturer/request_edit.html`, `app/templates/lecturer/grade_requests.html`, `app/templates/admin/grade_requests.html`, `app/templates/admin/grade_history.html`, `app/templates/admin/courses/detail.html`, `app/templates/student/courses_list.html`
  - `tests/test_p04.py`
- **Phần sửa thủ công nếu có:** Không có.
- **Công việc còn thiếu sau P04:** Tiếp tục triển khai P05–P08 (ba loại bảng điểm, ĐTB học kỳ/tích lũy, hoàn thiện Material Design 3 UI, dữ liệu giả lập đầy đủ, hướng dẫn và đóng gói v0).

---

## Mục 5 — P05 (Ba loại bảng điểm và tính ĐTB/tín chỉ)
- **Thời điểm thực tế:** 2026-12-04 17:28 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P05.md` (Prompt 05 — Ba loại bảng điểm và tính ĐTB/tín chỉ: FR-32–37).
- **Phản hồi thực tế của AI:** Đã triển khai đầy đủ 3 loại bảng điểm (Bảng điểm Lớp học phần, Bảng điểm Lớp chuyên ngành, Bảng điểm Cá nhân) và thuật toán tính ĐTB học kỳ, ĐTB tích lũy, tín chỉ đạt, tổng tín chỉ có ĐTK và xếp loại bằng `Decimal` `ROUND_HALF_UP` 2 chữ số thập phân ở tầng service; truy vấn set-based không N+1 bằng window function `ROW_NUMBER()`, bảo đảm hiển thị đủ cả học viên chưa có điểm, phân biệt rõ nhãn `Lần tính tích lũy` với `Đã khóa`, tuân thủ nghiêm ngặt riêng tư NFR-05 (không lộ ngày sinh, email, SĐT, quê quán) và phân quyền IDOR.
- **File / hàm / phần mã được sử dụng:**
  - `app/repositories/report_repository.py` (`list_lhp_for_transcript`, `get_lhp_transcript_rows`, `list_students_public_directory`, `get_student_public_header`, `fetch_enrollments_for_students`)
  - `app/services/report_service.py` (`compute_weighted_gpa`, `get_lhp_transcript`, `get_class_transcript`, `get_student_transcript`)
  - `app/routes/reports.py`
  - `app/templates/reports/lhp_list.html`, `app/templates/reports/lhp_transcript.html`, `app/templates/reports/class_transcript.html`, `app/templates/reports/students_directory.html`, `app/templates/reports/student_transcript.html`
  - `tests/test_p05.py`
- **Phần sửa thủ công nếu có:** Không có.
- **Công việc còn thiếu sau P05:** Tiếp tục P06–P08 (hoàn thiện giao diện Material Design 3, tích hợp & dữ liệu giả lập chuẩn, đóng gói v0).

---

## Mục 6 — P06 (Hoàn thiện giao diện Material Design 3)
- **Thời điểm thực tế:** 2026-12-04 17:35 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P06.md` (Prompt 06 — Hoàn thiện toàn bộ giao diện Material Design 3).
- **Phản hồi thực tế của AI:** Đã chuẩn hóa toàn bộ giao diện Material Design 3 sáng offline (`#F6F8FC`, `#1A73E8`, `#FFFFFF`, `#202124`), thống nhất chip trạng thái (`Đạt`/`Không đạt`/`Chưa đủ điểm`, `Chưa khóa`/`Đã khóa`), bổ sung sticky table headers, đồng bộ lọc Khoa -> Chuyên ngành -> Lớp, hoàn thiện dialog xác nhận trả focus + `Escape`, trang chủ điều hướng tác vụ theo 3 vai trò và kiểm thử render toàn bộ các màn hình (`tests/test_p06.py`).
- **File / hàm / phần mã được sử dụng:**
  - `app/static/css/app.css`, `app/static/js/app.js`
  - `app/templates/base.html`, `app/templates/home.html`, `app/templates/components/macros.html`
  - `app/templates/reports/*.html`, `app/templates/lecturer/course_detail.html`, `app/templates/admin/courses/detail.html`, `app/templates/student/courses_list.html`
  - `TRACEABILITY.md`, `tests/test_p06.py`
- **Phần sửa thủ công nếu có:** Không có.
- **Công việc còn thiếu sau P06:** Tiếp tục P07 (tích hợp ứng dụng, dữ liệu giả lập đầy đủ, kiểm tra hiệu năng/an toàn và hướng dẫn khởi động) và P08 (lưu bản v0 ZIP, hoàn thiện README và PROMPT_LOG).

---

## Mục 7 — P07 (Tích hợp ứng dụng, dữ liệu giả lập, hướng dẫn khởi động)
- **Thời điểm thực tế:** 2026-12-04 17:42 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/P07.md` (Prompt 07 — Tích hợp các phân hệ và hoàn thiện cách khởi động).
- **Phản hồi thực tế của AI:** Đã tích hợp hoàn chỉnh toàn bộ 39 chức năng FR-01–39, bổ sung dữ liệu demo tổng hợp cho học lại (`LHP-26HK2-IT102-DEMO` với `HVDEMO05`) và yêu cầu sửa điểm chờ duyệt/đã xử lý, tạo script khởi chạy local `scripts/run_local.ps1` và `scripts/run_local.sh`, hoàn thiện `README.md` và `TRACEABILITY.md`, kiểm thử thành công các lệnh CLI (`init-db`, `seed-demo`, `lock-due`, `lock-worker --once`, `backup-db`), kiểm thử khởi động thực tế Flask server trên `127.0.0.1:5000` (`/health` 200, `/login` 200) và toàn bộ bộ test `pytest`.
- **File / hàm / phần mã được sử dụng:**
  - `app/services/seed_service.py` (bổ sung LHP học lại và yêu cầu sửa điểm mẫu)
  - `scripts/run_local.ps1`, `scripts/run_local.sh`
  - `README.md`, `TRACEABILITY.md`, `tests/test_p07.py`
- **Phần sửa thủ công nếu có:** Không có.
- **Công việc còn thiếu sau P07:** Thực hiện P08 (đóng gói `artifacts/QLHV_v0.zip`, hoàn thiện `PROMPT_LOG.md`, `TASK_PROGRESS.md` và kiểm tra bàn giao cuối).

---

## Mục 8 — P08 (Lưu riêng phiên bản v0 và hoàn thiện tài liệu)
- **Thời điểm thực tế:** 2026-12-04 17:46 (+07:00)
- **Prompt nguồn nguyên văn:** Xem toàn văn tại `promts/MASTER_PROMPT.md` và `promts/P08.md` (Prompt 08 — Lưu riêng phiên bản v0 và hoàn thiện tài liệu), được điều phối qua yêu cầu thực hiện tuần tự P01–P08 của người dùng trong phiên làm việc hiện tại. Toàn bộ thư mục `promts/` được lưu kèm trong gói `artifacts/QLHV_v0.zip`.
- **Phản hồi thực tế của AI:** Đã rà soát hoàn chỉnh `README.md`, `TRACEABILITY.md`, `PROMPT_LOG.md`, `TASK_PROGRESS.md`; kiểm tra chưa có file `artifacts/QLHV_v0.zip` trước khi đóng gói; thực hiện nén toàn bộ mã nguồn v0 (loại trừ `.venv`, cache, `.env`, `instance/`, `.git`, `artifacts/`), ghi `artifacts/V0_MANIFEST.md` với giá trị SHA-256 thực tế sau khi nén và hoàn tất bàn giao.
- **File / hàm / phần mã được sử dụng:**
  - `README.md`, `TRACEABILITY.md`, `PROMPT_LOG.md`, `TASK_PROGRESS.md`, `database/migrations/.gitkeep`
  - `artifacts/QLHV_v0.zip`, `artifacts/V0_MANIFEST.md`
- **Phần sửa thủ công nếu có:** Không có.
- **Lệnh kiểm thử & vận hành đã chạy thực tế:**
  - `python -m flask --app run init-db`
  - `python -m flask --app run seed-demo`
  - `python -m flask --app run lock-due`
  - `python -m flask --app run lock-worker --once`
  - `python -m flask --app run backup-db`
  - `python -m flask --app run run --host 127.0.0.1 --port 5000` (kiểm tra `/health` -> 200, `/login` -> 200 và dừng tiến trình sau kiểm tra)
  - `python -m pytest -q --basetemp=.pytest_tmp`
- **Công việc còn thiếu:** Không còn thiếu chức năng nào trong phạm vi FR-01–FR-39 của v0. *(Lưu ý cho người dùng: phần nhật ký chi tiết nội dung hội thoại đầy đủ có thể dán bổ sung trực tiếp vào cuối file này từ lịch sử chat nếu cần lưu nguyên văn câu trả lời hiển thị).*
