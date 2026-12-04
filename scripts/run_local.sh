#!/usr/bin/env bash
# Khởi chạy ứng dụng web và worker khóa điểm tự động (Linux/macOS)
set -euo pipefail

PY="./.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Chưa thấy .venv. Hãy tạo venv và cài đặt requirements.txt trước." >&2
  exit 1
fi

"$PY" -m flask --app run init-db
"$PY" -m flask --app run seed-demo

"$PY" -m flask --app run lock-worker &
WORKER_PID=$!

cleanup() {
  if kill -0 "$WORKER_PID" 2>/dev/null; then
    kill "$WORKER_PID" || true
  fi
}
trap cleanup EXIT INT TERM

"$PY" -m flask --app run run --host 127.0.0.1 --port 5000
