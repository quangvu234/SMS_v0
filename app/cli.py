from __future__ import annotations

import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import click
from flask import Flask, current_app

from app.db import init_db_schema, open_connection, schema_exists
from app.errors import AppError
from app.services import grade_service, seed_service


def register_cli(app: Flask) -> None:
    """Đăng ký các lệnh Flask CLI cho khởi tạo, dữ liệu mẫu, khóa điểm và sao lưu."""

    @app.cli.command("init-db")
    def init_db_cmd() -> None:
        """Khởi tạo schema SQLite nếu DB chưa có bảng (không ghi đè DB hiện tại)."""
        db_path = current_app.config["DATABASE_PATH"]
        schema_path = current_app.config["SCHEMA_PATH"]
        conn = open_connection(db_path)
        try:
            created = init_db_schema(conn, schema_path)
        finally:
            conn.close()
        if created:
            click.echo(f"Đã khởi tạo schema CSDL tại: {db_path}")
        else:
            click.echo(f"CSDL đã có schema tại {db_path}, giữ nguyên dữ liệu hiện có.")

    @app.cli.command("create-admin")
    @click.option("--username", default=None, help="Tên đăng nhập Admin (mặc định từ DEMO_ADMIN_USERNAME).")
    @click.option("--password", default=None, help="Mật khẩu Admin (nếu bỏ trống sẽ đọc env hoặc hỏi ẩn).")
    def create_admin_cmd(username: str | None, password: str | None) -> None:
        """Tạo tài khoản Admin duy nhất nếu chưa có."""
        db_path = current_app.config["DATABASE_PATH"]
        schema_path = current_app.config["SCHEMA_PATH"]
        admin_user = username or current_app.config["DEMO_ADMIN_USERNAME"]
        admin_pw = password or current_app.config["DEMO_ADMIN_PASSWORD"]
        if not admin_pw:
            admin_pw = click.prompt("Nhập mật khẩu cho tài khoản Admin", hide_input=True, confirmation_prompt=True)

        conn = open_connection(db_path)
        try:
            init_db_schema(conn, schema_path)
            created = seed_service.ensure_admin_account(conn, admin_user, admin_pw)
        except AppError as exc:
            raise click.ClickException(exc.message) from exc
        finally:
            conn.close()

        if created:
            click.echo(f"Đã tạo tài khoản Admin: {admin_user}")
        else:
            click.echo("Tài khoản Admin đã tồn tại (hệ thống chỉ cho phép 1 tài khoản Admin).")

    @app.cli.command("seed-demo")
    @click.option("--admin-username", default=None, help="Tên đăng nhập Admin giả lập.")
    @click.option("--admin-password", default=None, help="Mật khẩu Admin giả lập (nếu chưa có Admin).")
    def seed_demo_cmd(admin_username: str | None, admin_password: str | None) -> None:
        """Tạo dữ liệu giả lập mẫu (an toàn khi chạy lại nhiều lần, không ghi đè)."""
        db_path = current_app.config["DATABASE_PATH"]
        schema_path = current_app.config["SCHEMA_PATH"]
        user = admin_username or current_app.config["DEMO_ADMIN_USERNAME"]
        pw = admin_password or current_app.config["DEMO_ADMIN_PASSWORD"]

        conn = open_connection(db_path)
        try:
            init_db_schema(conn, schema_path)
            from app.repositories import account_repository

            if account_repository.get_admin(conn) is None and not pw:
                pw = click.prompt(
                    f"Nhập mật khẩu cho tài khoản Admin '{user}'",
                    hide_input=True,
                    confirmation_prompt=True,
                )
            summary = seed_service.seed_demo_data(
                conn,
                admin_username=user,
                admin_password=pw or None,
                tz_name=current_app.config["APP_TIMEZONE"],
            )
        except AppError as exc:
            raise click.ClickException(exc.message) from exc
        finally:
            conn.close()

        click.echo("Hoàn tất seed dữ liệu mẫu:")
        for key, count in summary.items():
            click.echo(f"  - {key}: {count}")

    @app.cli.command("lock-due")
    def lock_due_cmd() -> None:
        """Khóa tất cả lớp học phần đã đến hạn khóa điểm (an toàn khi gọi lại)."""
        db_path = current_app.config["DATABASE_PATH"]
        conn = open_connection(db_path)
        try:
            if not schema_exists(conn):
                raise click.ClickException("CSDL chưa được khởi tạo. Chạy init-db trước.")
            result = grade_service.lock_due_courses(conn)
        finally:
            conn.close()
        click.echo(
            f"Đã kiểm tra khóa đến hạn: {result['locked_courses']} lớp được khóa, "
            f"{result['zeroed_records']} kết quả thiếu điểm được gán 0."
        )

    @app.cli.command("lock-worker")
    @click.option("--interval", type=int, default=None, help="Chu kỳ kiểm tra (giây, tối đa 60s).")
    @click.option("--once", is_flag=True, help="Chỉ chạy một lượt rồi thoát.")
    def lock_worker_cmd(interval: int | None, once: bool) -> None:
        """Worker định kỳ tự động khóa các lớp học phần đến hạn."""
        poll_sec = interval if interval is not None else int(current_app.config["AUTO_LOCK_POLL_SECONDS"])
        poll_sec = max(5, min(60, poll_sec))
        db_path = current_app.config["DATABASE_PATH"]

        click.echo(f"Khởi động lock-worker (chu kỳ {poll_sec} giây). Nhấn Ctrl+C để dừng.")
        while True:
            conn = open_connection(db_path)
            try:
                if schema_exists(conn):
                    res = grade_service.lock_due_courses(conn)
                    if res["locked_courses"] > 0:
                        click.echo(
                            f"[{datetime.now().isoformat(timespec='seconds')}] "
                            f"Đã khóa {res['locked_courses']} LHP, gán 0 cho {res['zeroed_records']} kết quả."
                        )
            finally:
                conn.close()

            if once:
                break
            time.sleep(poll_sec)

    @app.cli.command("backup-db")
    def backup_db_cmd() -> None:
        """Sao lưu nóng CSDL SQLite bằng SQLite Backup API."""
        db_path = Path(current_app.config["DATABASE_PATH"])
        if not db_path.exists():
            raise click.ClickException(f"Không tìm thấy file CSDL: {db_path}")

        backup_dir = Path(current_app.config["BACKUP_DIR"])
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = backup_dir / f"qlhv_backup_{stamp}.db"

        src_conn = open_connection(str(db_path))
        dest_conn = sqlite3.connect(str(dest_path))
        try:
            src_conn.backup(dest_conn)
        finally:
            dest_conn.close()
            src_conn.close()
        click.echo(f"Đã sao lưu CSDL thành công tới: {dest_path}")
