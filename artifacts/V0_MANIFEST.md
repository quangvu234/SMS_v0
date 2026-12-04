# Thông tin đóng gói phiên bản v0 (`V0_MANIFEST`)

- **Phiên bản:** `v0`
- **Ngày giờ tạo thực tế:** 2026-12-04 17:50 (+07:00)
- **Đường dẫn tệp lưu trữ:** `artifacts/QLHV_v0.zip`
- **Kích thước:** 202,908 bytes (112 tệp)
- **SHA-256:** `17424dd34f2321e7313456d5834fd01fe5d954e8d77bc169592d614cd09c5f09`

## Thành phần chính trong `QLHV_v0.zip`
- `app/`: Mã nguồn Flask Application Factory, Blueprints (`routes/`), tầng nghiệp vụ (`services/`), truy vấn SQL tham số hóa (`repositories/`), giao diện Jinja2 Material Design 3 (`templates/`) và tài nguyên tĩnh offline (`static/`).
- `database/`: `schema.sql` (15 bảng, index, generated columns, triggers) và thư mục `migrations/`.
- `scripts/`: `run_local.ps1`, `run_local.sh`.
- `tests/`: Bộ kiểm thử tự động `test_p01.py` – `test_p07.py` (13 test cases đã pass).
- `promts/`: Toàn văn các prompt `MASTER_PROMPT.md`, `P01.md` – `P08.md`.
- Tài liệu gốc: `README.md`, `TRACEABILITY.md`, `PROMPT_LOG.md`, `TASK_PROGRESS.md`, `run.py`, `requirements.txt`, `.env.example`, `.gitignore`.
- **Đã loại trừ:** `.venv/`, `.env`, `instance/` (CSDL local & backups), `artifacts/`, `__pycache__/`, `.pytest_cache/`, `.pytest_tmp/`, `.git/`.

## Hướng dẫn giải nén và khởi động từ bản v0
1. Giải nén `QLHV_v0.zip` vào một thư mục mới.
2. Tạo môi trường ảo Python >= 3.11 và cài thư viện:
   - Windows (PowerShell): `python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt`
   - Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Sao chép `.env.example` thành `.env` và cấu hình `SECRET_KEY`, `DEMO_ADMIN_PASSWORD`.
4. Khởi tạo CSDL và dữ liệu giả lập:
   - `python -m flask --app run init-db`
   - `python -m flask --app run seed-demo`
5. Chạy web server tại Terminal 1 và worker khóa điểm tự động tại Terminal 2:
   - Terminal 1: `python -m flask --app run run --host 127.0.0.1 --port 5000`
   - Terminal 2: `python -m flask --app run lock-worker`
6. Truy cập `http://127.0.0.1:5000`.
