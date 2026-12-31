"""Test-database resolution, safety guard and per-test isolation."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import conftest
from app.db.connection import get_connection
from db_helpers import BUSINESS_TABLES, table_counts

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _insert_one_row_in_every_business_table():
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO accounts (username_lower, username, user_id, password_hash, "
            "created_at) VALUES ('alice', 'Alice', 'user_alice', 'hash', now())"
        )
        conn.execute(
            "INSERT INTO account_events (user_id, username, action, reason) "
            "VALUES ('user_alice', 'Alice', 'disable', 'sample')"
        )
        conn.execute(
            "INSERT INTO credit_wallets (user_id, balance) "
            "VALUES ('user_alice', 100)"
        )
        conn.execute(
            "INSERT INTO credit_transactions "
            "(user_id, action, delta, balance_after) "
            "VALUES ('user_alice', 'signup', 100, 100)"
        )
        conn.execute(
            "INSERT INTO user_profiles (user_id, profile) "
            "VALUES ('user_alice', '{\"user_id\": \"user_alice\"}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO point_libraries (user_id, data) "
            "VALUES ('user_alice', '{\"user_id\": \"user_alice\"}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO point_library_backups (user_id, name, data) "
            "VALUES ('user_alice', 'user_alice-1.json', '{}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO resume_snapshots (user_id, data) "
            "VALUES ('user_alice', '{}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO chat_sessions (session_id, data) "
            "VALUES ('user_alice', '[]'::jsonb)"
        )
        conn.execute(
            "INSERT INTO llm_usage_events (\"time\", purpose, model, attempts, outcome, "
            "prompt_tokens, completion_tokens, tokens_estimated) "
            "VALUES (now(), 'chat', 'model', 1, 'success', 1, 1, false)"
        )


def test_every_business_table_is_writable_with_one_row():
    _insert_one_row_in_every_business_table()
    assert table_counts() == {table: 1 for table in BUSINESS_TABLES}


def test_previous_test_rows_are_truncated_and_migrations_remain():
    assert table_counts() == {table: 0 for table in BUSINESS_TABLES}
    with get_connection() as conn:
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
    assert versions == [1, 2, 3, 4]


def test_resolver_ignores_production_database_url(monkeypatch):
    monkeypatch.delenv("FLUXCV_TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "FLUXCV_DATABASE_URL",
        "postgresql://user:prod-secret@prod.example:5432/fluxcv",
    )
    assert (
        conftest._resolve_test_database_url()
        == conftest.DEFAULT_TEST_DATABASE_URL
    )


def test_resolver_rejects_database_not_ending_in_test(monkeypatch):
    secret = "prod-secret-value"
    monkeypatch.setenv(
        "FLUXCV_TEST_DATABASE_URL",
        f"postgresql://user:{secret}@127.0.0.1:5432/fluxcv_prod",
    )
    with pytest.raises(RuntimeError) as info:
        conftest._resolve_test_database_url()
    message = str(info.value)
    assert "must end with _test" in message
    assert secret not in message
    assert "postgresql://" not in message


def test_conftest_subprocess_does_not_read_production_url(tmp_path):
    env = dict(os.environ)
    for key in (
        "FLUXCV_TEST_DATABASE_URL",
        "FLUXCV_DATABASE_URL",
        "FLUXCV_SEED_DEMO_DATA",
        "FLUXCV_ENV_FILE",
        "DATA_DIR",
    ):
        env.pop(key, None)
    env_file = tmp_path / "empty.env"
    env_file.write_text("", encoding="utf-8")
    env["FLUXCV_ENV_FILE"] = str(env_file)
    env["DATA_DIR"] = str(tmp_path / "data")
    env["FLUXCV_DATABASE_URL"] = (
        "postgresql://user:prod-secret@prod.example:5432/fluxcv"
    )
    script = (
        "import sys; sys.path.insert(0, 'tests'); import conftest; "
        "print(conftest.TEST_DATABASE_URL)"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == conftest.DEFAULT_TEST_DATABASE_URL
    assert "postgresql://user:prod-secret" not in result.stdout + result.stderr
