from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from app import create_app
from app.db import init_db_schema, open_connection
from app.services import seed_service


def test_csrf_enforced_when_enabled(tmp_path: Path):
    db_file = tmp_path / "csrf.db"
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": True,
            "DATABASE_PATH": str(db_file),
            "DEMO_ADMIN_USERNAME": "demo_admin",
            "DEMO_ADMIN_PASSWORD": "AdminTestPassword123",
        }
    )
    conn = open_connection(str(db_file))
    init_db_schema(conn, app.config["SCHEMA_PATH"])
    seed_service.seed_demo_data(
        conn, admin_username="demo_admin", admin_password="AdminTestPassword123"
    )
    conn.close()

    client = app.test_client()
    # POST /login without CSRF token -> redirected by CSRFError handler with flash message
    resp = client.post(
        "/login",
        data={"username": "demo_admin", "password": "AdminTestPassword123"},
        follow_redirects=False,
    )
    assert resp.status_code == 302


def test_cli_init_seed_worker_backup_and_demo_completeness(tmp_path: Path):
    db_file = tmp_path / "cli_demo.db"
    backup_dir = tmp_path / "backups"
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "BACKUP_DIR": str(backup_dir),
            "DEMO_ADMIN_USERNAME": "demo_admin",
            "DEMO_ADMIN_PASSWORD": "AdminTestPassword123",
        }
    )
    runner = app.test_cli_runner()

    assert runner.invoke(args=["init-db"]).exit_code == 0
    assert runner.invoke(args=["seed-demo"]).exit_code == 0
    assert runner.invoke(args=["lock-worker", "--once"]).exit_code == 0
    res_bak = runner.invoke(args=["backup-db"])
    assert res_bak.exit_code == 0
    assert len(list(backup_dir.glob("qlhv_backup_*.db"))) == 1

    conn = open_connection(str(db_file))
    retake_cnt = conn.execute(
        "SELECT COUNT(*) FROM ket_qua_hoc_tap WHERE nguon_ghi_danh = 'RETAKE'"
    ).fetchone()[0]
    pending_cnt = conn.execute(
        "SELECT COUNT(*) FROM yeu_cau_sua_diem WHERE trang_thai = 'CHO_DUYET'"
    ).fetchone()[0]
    rejected_cnt = conn.execute(
        "SELECT COUNT(*) FROM yeu_cau_sua_diem WHERE trang_thai = 'TU_CHOI'"
    ).fetchone()[0]
    conn.close()
    assert retake_cnt >= 1
    assert pending_cnt >= 1
    assert rejected_cnt >= 1
