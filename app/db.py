from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from flask import Flask, current_app, g


def open_connection(db_path: str) -> sqlite3.Connection:
    """Mở kết nối SQLite chuẩn hóa với foreign_keys=ON, busy_timeout và WAL."""
    path = Path(db_path)
    if db_path != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(
        db_path,
        detect_types=sqlite3.PARSE_DECLTYPES,
        isolation_level=None,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def get_db() -> sqlite3.Connection:
    """Lấy kết nối SQLite gắn với vòng đời request hiện tại."""
    if "db" not in g:
        g.db = open_connection(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_exc: BaseException | None = None) -> None:
    """Đóng kết nối SQLite cuối request."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection, immediate: bool = True) -> Iterator[sqlite3.Connection]:
    """Context manager giao dịch nguyên tử; mặc định BEGIN IMMEDIATE để tránh race condition."""
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE;" if immediate else "BEGIN;")
    try:
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise


def schema_exists(conn: sqlite3.Connection) -> bool:
    """Kiểm tra DB đã có schema cơ bản hay chưa."""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'tai_khoan';"
    ).fetchone()
    return row is not None


def init_db_schema(conn: sqlite3.Connection, schema_path: str) -> bool:
    """
    Khởi tạo schema từ file SQL nếu DB chưa có bảng.
    Trả về True nếu vừa khởi tạo mới, False nếu đã tồn tại (không ghi đè).
    """
    if schema_exists(conn):
        return False
    sql = Path(schema_path).read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.execute("PRAGMA foreign_keys = ON;")
    return True


def init_app_db(app: Flask) -> None:
    """Đăng ký teardown đóng DB cho Flask app."""
    app.teardown_appcontext(close_db)
