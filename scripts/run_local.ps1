# Khởi chạy ứng dụng web và worker khóa điểm tự động (Windows PowerShell)
$ErrorActionPreference = "Stop"

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Error "Chưa thấy .venv. Hãy tạo venv và chạy 'pip install -r requirements.txt' trước."
}

& $py -m flask --app run init-db
& $py -m flask --app run seed-demo

Write-Host "Đang khởi động worker khóa điểm tự động ở cửa sổ nền..."
$worker = Start-Process -FilePath $py -ArgumentList "-m", "flask", "--app", "run", "lock-worker" -PassThru

try {
    Write-Host "Khởi động Flask server tại http://127.0.0.1:5000 (nhấn Ctrl+C để dừng)..."
    & $py -m flask --app run run --host 127.0.0.1 --port 5000
} finally {
    if ($worker -and -not $worker.HasExited) {
        Stop-Process -Id $worker.Id -Force
        Write-Host "Đã dừng lock-worker."
    }
}
