# Bảng truy vết chức năng (TRACEABILITY)

Ánh xạ đầy đủ 39 yêu cầu chức năng (**FR-01 – FR-39**), giao diện và hạn chế thực tế của phiên bản **v0**.

## 1. Bảng ánh xạ FR-01 – FR-39

| Mã FR | Tên chức năng | Trạng thái | Route | Service | Repository | Template |
|---|---|---|---|---|---|---|
| FR-01 | Đăng nhập, đăng xuất | Đã triển khai | `app/routes/auth.py` (`login`, `logout`) | `auth_service.py` | `account_repository.py` | `auth/login.html` |
| FR-02 | Đổi mật khẩu (bắt buộc lần đầu / sau reset) | Đã triển khai | `app/routes/auth.py` (`change_password`) | `auth_service.py` | `account_repository.py` | `auth/change_password.html` |
| FR-03 | Khóa tạm đăng nhập (5 lần sai / 15 phút) | Đã triển khai | `app/routes/auth.py` | `auth_service.py` | `account_repository.py` | `auth/login.html` |
| FR-04 | Quản lý tài khoản (Admin) | Đã triển khai | `app/routes/admin.py` (`accounts_*`) | `account_service.py` | `account_repository.py` | `admin/accounts/list.html` |
| FR-05 | Quản lý khoa | Đã triển khai | `app/routes/admin_catalog.py` (`khoa_*`) | `catalog_service.py` | `catalog_repository.py` | `admin/catalog/khoa_*.html` |
| FR-06 | Quản lý chuyên ngành | Đã triển khai | `app/routes/admin_catalog.py` (`chuyen_nganh_*`) | `catalog_service.py` | `catalog_repository.py` | `admin/catalog/chuyen_nganh_*.html` |
| FR-07 | Quản lý khóa tuyển sinh | Đã triển khai | `app/routes/admin_catalog.py` (`khoa_ts_*`) | `catalog_service.py` | `catalog_repository.py` | `admin/catalog/khoa_ts_*.html` |
| FR-08 | Quản lý lớp chuyên ngành | Đã triển khai | `app/routes/admin_catalog.py` (`lop_cn_*`) | `catalog_service.py` | `catalog_repository.py` | `admin/catalog/lop_cn_*.html` |
| FR-09 | Quản lý môn học | Đã triển khai | `app/routes/admin_catalog.py` (`mon_hoc_*`) | `catalog_service.py` | `catalog_repository.py` | `admin/catalog/mon_hoc_*.html` |
| FR-10 | Quản lý học kỳ | Đã triển khai | `app/routes/admin_catalog.py` (`hoc_ky_*`) | `catalog_service.py` | `catalog_repository.py` | `admin/catalog/hoc_ky_*.html` |
| FR-11 | Thêm hồ sơ học viên | Đã triển khai | `app/routes/admin_profiles.py` (`sinh_vien_create`) | `profile_service.py` | `profile_repository.py`, `account_repository.py` | `admin/profiles/sinh_vien_form.html` |
| FR-12 | Sửa/xóa hồ sơ học viên | Đã triển khai | `app/routes/admin_profiles.py` (`sinh_vien_edit`, `sinh_vien_delete`) | `profile_service.py` | `profile_repository.py`, `account_repository.py` | `admin/profiles/sinh_vien_*.html` |
| FR-13 | Cập nhật trạng thái học viên | Đã triển khai | `app/routes/admin_profiles.py` (`sinh_vien_edit`) | `profile_service.py` | `profile_repository.py` | `admin/profiles/sinh_vien_form.html` |
| FR-14 | Quản lý hồ sơ giảng viên | Đã triển khai | `app/routes/admin_profiles.py` (`giang_vien_*`) | `profile_service.py` | `profile_repository.py`, `account_repository.py` | `admin/profiles/giang_vien_*.html` |
| FR-15 | Xem hồ sơ cá nhân | Đã triển khai | `app/routes/main.py` (`profile`) | `profile_service.py` | `profile_repository.py` | `profile.html` |
| FR-16 | Tạo lớp học phần | Đã triển khai | `app/routes/admin_courses.py` (`lhp_create`) | `course_service.py` | `course_repository.py`, `enrollment_repository.py` | `admin/courses/create.html` |
| FR-17 | Ghi danh tự động | Đã triển khai | `app/routes/admin_courses.py` (`lhp_create`) | `course_service.py` | `enrollment_repository.py` | `admin/courses/detail.html` |
| FR-18 | Xóa lớp học phần | Đã triển khai | `app/routes/admin_courses.py` (`lhp_delete`) | `course_service.py` | `course_repository.py` | `admin/courses/detail.html` |
| FR-19 | Ghi danh học lại | Đã triển khai | `app/routes/admin_courses.py` (`lhp_retake`) | `enrollment_service.py` | `enrollment_repository.py` | `admin/courses/retake.html` |
| FR-20 | Xóa ghi danh | Đã triển khai | `app/routes/admin_courses.py` (`lhp_delete_enrollment`) | `enrollment_service.py` | `enrollment_repository.py` | `admin/courses/detail.html` |
| FR-21 | Danh sách lớp phụ trách (GV) | Đã triển khai | `app/routes/lecturer.py` (`courses_list`, `course_detail`) | `course_service.py` | `course_repository.py`, `enrollment_repository.py` | `lecturer/courses_list.html`, `lecturer/course_detail.html` |
| FR-22 | Danh sách lớp của tôi (HV) | Đã triển khai | `app/routes/student.py` (`courses_list`) | `course_service.py` | `course_repository.py` | `student/courses_list.html` |
| FR-23 | Nhập/sửa điểm | Đã triển khai | `app/routes/lecturer.py` (`save_grades`) | `grade_service.py` | `grade_repository.py` | `lecturer/course_detail.html` |
| FR-24 | Tính điểm tự động | Đã triển khai | `app/routes/lecturer.py`, `reports.py` | `grade_service.py` | `database/schema.sql` (generated cols) | `lecturer/course_detail.html` |
| FR-25 | Khóa điểm thủ công | Đã triển khai | `app/routes/admin_courses.py` (`lhp_lock`) | `grade_service.py` | `course_repository.py`, `grade_repository.py` | `admin/courses/detail.html` |
| FR-26 | Khóa điểm tự động đến hạn | Đã triển khai | `app/cli.py` (`lock-due`, `lock-worker`) | `grade_service.py` (`lock_due_courses`) | `course_repository.py`, `grade_repository.py` | — |
| FR-27 | Bảo vệ bảng điểm đã khóa | Đã triển khai | `app/routes/lecturer.py` | `grade_service.py` | `database/schema.sql` (triggers) | `lecturer/course_detail.html` |
| FR-28 | Gửi yêu cầu sửa điểm | Đã triển khai | `app/routes/lecturer.py` (`request_grade_edit`) | `grade_request_service.py` | `grade_request_repository.py` | `lecturer/request_edit.html` |
| FR-29 | Duyệt/từ chối yêu cầu sửa điểm | Đã triển khai | `app/routes/admin.py` (`grade_request_approve`, `grade_request_reject`) | `grade_request_service.py` | `grade_request_repository.py`, `grade_repository.py` | `admin/grade_requests.html` |
| FR-30 | Xem trạng thái yêu cầu sửa điểm | Đã triển khai | `app/routes/admin.py`, `app/routes/lecturer.py` | `grade_request_service.py` | `grade_request_repository.py` | `admin/grade_requests.html`, `lecturer/grade_requests.html` |
| FR-31 | Lịch sử thay đổi điểm | Đã triển khai | `app/routes/admin.py` (`grade_history`) | `grade_service.py` | `grade_repository.py` | `admin/grade_history.html` |
| FR-32 | Bảng điểm lớp học phần | Đã triển khai | `app/routes/reports.py` (`lhp_list`, `lhp_transcript`) | `report_service.py` | `report_repository.py` | `reports/lhp_list.html`, `reports/lhp_transcript.html` |
| FR-33 | Bảng điểm lớp chuyên ngành | Đã triển khai | `app/routes/reports.py` (`class_transcript`) | `report_service.py` | `report_repository.py` | `reports/class_transcript.html` |
| FR-34 | Bảng điểm cá nhân | Đã triển khai | `app/routes/reports.py` (`my_transcript`, `student_transcript`, `students_directory`) | `report_service.py` | `report_repository.py` | `reports/student_transcript.html`, `reports/students_directory.html` |
| FR-35 | Tính ĐTB học kỳ | Đã triển khai | `app/routes/reports.py` | `report_service.py` (`compute_weighted_gpa`) | `report_repository.py` | `reports/class_transcript.html`, `reports/student_transcript.html` |
| FR-36 | Tính ĐTB tích lũy | Đã triển khai | `app/routes/reports.py` | `report_service.py` (`compute_weighted_gpa`) | `report_repository.py` | `reports/class_transcript.html`, `reports/student_transcript.html` |
| FR-37 | Tìm kiếm, lọc, phân trang | Đã triển khai | Toàn bộ routes danh sách & bảng điểm | Các service tương ứng | Các repository tương ứng | `components/macros.html` (`pagination_bar`) |
| FR-38 | Ghi nhật ký nghiệp vụ | Đã triển khai | Các route ghi nghiệp vụ | `audit_service.py` | `audit_repository.py` | — |
| FR-39 | Xem nhật ký (Admin) | Đã triển khai | `app/routes/admin.py` (`audit_logs`) | `audit_service.py` | `audit_repository.py` | `admin/audit_logs.html` |

## 2. Giao diện và Component dùng lại
- **Layout & Component (`app/templates/`):**
  - `base.html`: Layout Material Design 3 (`#F6F8FC` / `#1A73E8` / `#FFFFFF`), sidebar điều hướng theo vai trò, mobile drawer (`aria-expanded`), top app bar (tên người dùng, vai trò, đổi mật khẩu, đăng xuất POST), snackbar `aria-live`, dialog xác nhận bàn phím (`Escape` & trả focus).
  - `components/macros.html`: `status_chip`, `grade_result_chip`, `lock_status_chip`, `breadcrumbs`, `csrf_input`, `empty_state`, `pagination_bar`.
  - `static/css/app.css`, `static/js/app.js`: Tài nguyên tĩnh local 100% (không CDN), hỗ trợ responsive 360px / 768px / 1280px, bảng cuộn ngang có sticky header, lọc đồng bộ Khoa → Chuyên ngành → Lớp.

## 3. Chức năng chưa sinh / Hạn chế thực tế (theo phạm vi v0)
- **Không có chức năng FR-01–39 nào bị thiếu.**
- **Ngoài phạm vi cố ý không xây dựng:** học phí, thời khóa biểu, phòng học, điểm danh, sinh viên tự đăng ký, phân bổ chuyên ngành, chương trình đào tạo, xét điều kiện tốt nghiệp tự động, chuyển lớp chuyên ngành, học cải thiện, bảng xếp hạng, dashboard biểu đồ, Import/Export Excel/PDF, gửi email, phân cấp Admin.
- **Hạn chế kỹ thuật môi trường demo:** Dùng SQLite local (`instance/qlhv.db`), chạy chế độ phát triển `localhost` HTTP (`SESSION_COOKIE_SECURE=0` mặc định cho HTTP local; cần bật HTTPS và `SESSION_COOKIE_SECURE=1` nếu triển khai mạng). Tác vụ tự khóa `lock-worker` chạy ở tiến trình riêng; nếu chưa bật `lock-worker`, request nhập điểm vẫn bị chặn ngay khi quá hạn, còn việc gán `0` và cập nhật trạng thái `DA_KHOA` sẽ thực hiện khi chạy `lock-due` hoặc bật lại `lock-worker`.
