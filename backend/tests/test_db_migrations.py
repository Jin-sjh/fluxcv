"""Schema migration runner, connection errors and migrate CLI contracts."""

import os
import subprocess
from datetime import timezone
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import bcrypt
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import migrations
from app.db.connection import close_database, get_connection
from app.db.migrations import MIGRATION_LOCK_KEY, apply_migrations
from app.main import app
from app.services import credits

BACKEND_DIR = Path(__file__).resolve().parent.parent

TEST_DATABASE_URL = os.environ.get(
    "FLUXCV_TEST_DATABASE_URL",
    "postgresql://postgres@127.0.0.1:5432/fluxcv_test",
)
assert urlsplit(TEST_DATABASE_URL).path.lstrip("/").endswith("_test")

_ALL_TABLES = (
    "accounts",
    "account_events",
    "credit_wallets",
    "credit_transactions",
    "user_profiles",
    "point_libraries",
    "point_library_backups",
    "resume_snapshots",
    "chat_sessions",
    "llm_usage_events",
    "schema_migrations",
)
_EXPECTED_TABLES = {
    "accounts",
    "account_events",
    "credit_wallets",
    "credit_transactions",
    "user_profiles",
    "point_libraries",
    "point_library_backups",
    "resume_snapshots",
    "chat_sessions",
    "llm_usage_events",
    "schema_migrations",
}


def _reset_schema():
    close_database()
    settings.FLUXCV_DATABASE_URL = TEST_DATABASE_URL
    with get_connection() as conn:
        for table in _ALL_TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table} CASCADE")


@pytest.fixture(autouse=True)
def _database(_clean_database, monkeypatch):
    original_migrations = migrations.MIGRATIONS
    monkeypatch.setattr(settings, "FLUXCV_DATABASE_URL", TEST_DATABASE_URL)
    _reset_schema()
    yield
    migrations.MIGRATIONS = original_migrations
    _reset_schema()
    apply_migrations()


def _subprocess_env(tmp_path: Path, extra: dict = None) -> dict:
    env = dict(os.environ)
    for key in (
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
    env.update(extra or {})
    return env


def test_apply_migrations_creates_all_tables_and_records_version():
    assert apply_migrations() == 4
    with get_connection() as conn:
        tables = {
            row["tablename"]
            for row in conn.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            ).fetchall()
        }
        assert tables == _EXPECTED_TABLES

        versions = conn.execute(
            "SELECT version, name FROM schema_migrations ORDER BY version"
        ).fetchall()
        assert [(row["version"], row["name"]) for row in versions] == [
            (1, "create_storage_tables"),
            (2, "account_governance"),
            (3, "credits_billing"),
            (4, "point_expressions_v4"),
        ]

        constraints = {
            row["conname"]
            for row in conn.execute(
                "SELECT conname FROM pg_constraint "
                "WHERE conrelid = 'accounts'::regclass"
            ).fetchall()
        }
        assert {"accounts_pkey", "accounts_user_id_key"} <= constraints

        account_columns = {
            row["column_name"]: {
                "nullable": row["is_nullable"],
                "default": row["column_default"],
            }
            for row in conn.execute(
                "SELECT column_name, is_nullable, column_default "
                "FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'accounts'"
            ).fetchall()
        }
        assert account_columns["status"] == {
            "nullable": "NO",
            "default": "'active'::text",
        }
        assert account_columns["disabled_at"]["nullable"] == "YES"
        assert account_columns["disabled_reason"]["nullable"] == "YES"

        status_checks = [
            row["pg_get_constraintdef"]
            for row in conn.execute(
                "SELECT pg_get_constraintdef(oid) AS pg_get_constraintdef "
                "FROM pg_constraint "
                "WHERE conrelid = 'accounts'::regclass AND contype = 'c'"
            ).fetchall()
        ]
        assert any(
            "status" in definition
            and "active" in definition
            and "disabled" in definition
            for definition in status_checks
        ), status_checks

        event_columns = {
            row["column_name"]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'account_events'"
            ).fetchall()
        }
        assert {
            "id",
            "user_id",
            "username",
            "action",
            "reason",
            "created_at",
        } <= event_columns

        event_checks = [
            row["pg_get_constraintdef"]
            for row in conn.execute(
                "SELECT pg_get_constraintdef(oid) AS pg_get_constraintdef "
                "FROM pg_constraint "
                "WHERE conrelid = 'account_events'::regclass AND contype = 'c'"
            ).fetchall()
        ]
        assert any(
            "action" in definition
            and all(
                action in definition
                for action in ("disable", "enable", "revoke_sessions", "delete")
            )
            for definition in event_checks
        ), event_checks

        event_fks = conn.execute(
            "SELECT count(*) AS count FROM pg_constraint "
            "WHERE conrelid = 'account_events'::regclass AND contype = 'f'"
        ).fetchone()["count"]
        assert event_fks == 0

        event_indexes = {
            row["indexname"]
            for row in conn.execute(
                "SELECT indexname FROM pg_indexes "
                "WHERE schemaname = 'public' AND tablename = 'account_events'"
            ).fetchall()
        }
        assert "account_events_created_at_idx" in event_indexes

        usage_columns = {
            row["column_name"]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'llm_usage_events'"
            ).fetchall()
        }
        assert {
            "id",
            "time",
            "purpose",
            "model",
            "attempts",
            "outcome",
            "prompt_tokens",
            "completion_tokens",
            "tokens_estimated",
            "total_tokens",
            "reasoning_tokens",
            "cached_tokens",
            "latency_ms",
            "provider",
            "outcome_reason",
            "cost",
            "currency",
        } <= usage_columns

        wallet_columns = {
            row["column_name"]: {
                "nullable": row["is_nullable"],
                "default": row["column_default"],
            }
            for row in conn.execute(
                "SELECT column_name, is_nullable, column_default "
                "FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'credit_wallets'"
            ).fetchall()
        }
        assert set(wallet_columns) == {
            "user_id",
            "balance",
            "created_at",
            "updated_at",
        }
        assert wallet_columns["balance"] == {
            "nullable": "NO",
            "default": "0",
        }
        assert wallet_columns["created_at"]["nullable"] == "NO"
        assert wallet_columns["updated_at"]["nullable"] == "NO"
        wallet_constraints = {
            row["conname"]
            for row in conn.execute(
                "SELECT conname FROM pg_constraint "
                "WHERE conrelid = 'credit_wallets'::regclass"
            ).fetchall()
        }
        assert "credit_wallets_pkey" in wallet_constraints

        transaction_columns = {
            row["column_name"]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'credit_transactions'"
            ).fetchall()
        }
        assert {
            "id",
            "user_id",
            "action",
            "delta",
            "balance_after",
            "reason",
            "purpose",
            "model",
            "total_tokens",
            "usage_event_id",
            "created_at",
        } <= transaction_columns

        transaction_checks = [
            row["pg_get_constraintdef"]
            for row in conn.execute(
                "SELECT pg_get_constraintdef(oid) AS pg_get_constraintdef "
                "FROM pg_constraint "
                "WHERE conrelid = 'credit_transactions'::regclass AND contype = 'c'"
            ).fetchall()
        ]
        assert any(
            "action" in definition
            and all(action in definition for action in ("signup", "usage", "admin_adjust"))
            for definition in transaction_checks
        ), transaction_checks
        assert any(
            "delta" in definition and "<>" in definition
            for definition in transaction_checks
        ), transaction_checks

        for table in ("credit_wallets", "credit_transactions"):
            fks = conn.execute(
                "SELECT count(*) AS count FROM pg_constraint "
                "WHERE conrelid = %s::regclass AND contype = 'f'",
                (table,),
            ).fetchone()["count"]
            assert fks == 0

        transaction_indexes = {
            row["indexname"]: row["indexdef"]
            for row in conn.execute(
                "SELECT indexname, indexdef FROM pg_indexes "
                "WHERE schemaname = 'public' AND tablename = 'credit_transactions'"
            ).fetchall()
        }
        assert "credit_transactions_created_at_idx" in transaction_indexes
        assert "credit_transactions_user_id_created_at_idx" in transaction_indexes
        assert (
            "credit_transactions_usage_event_id_key" in transaction_indexes
        )
        assert "UNIQUE" in transaction_indexes[
            "credit_transactions_usage_event_id_key"
        ].upper()
        assert "WHERE" in transaction_indexes[
            "credit_transactions_usage_event_id_key"
        ].upper()
        assert "NOT NULL" in transaction_indexes[
            "credit_transactions_usage_event_id_key"
        ].upper()


def test_apply_migrations_is_idempotent():
    assert apply_migrations() == 4
    with get_connection() as conn:
        applied_before = conn.execute(
            "SELECT version, applied_at FROM schema_migrations ORDER BY version"
        ).fetchall()
    assert apply_migrations() == 4
    with get_connection() as conn:
        applied_after = conn.execute(
            "SELECT version, applied_at FROM schema_migrations ORDER BY version"
        ).fetchall()
    assert [(r["version"], r["applied_at"]) for r in applied_after] == [
        (r["version"], r["applied_at"]) for r in applied_before
    ]


def test_apply_migrations_waits_for_advisory_lock():
    result = {}
    started = threading.Event()

    def run_migrations():
        started.set()
        try:
            result["version"] = apply_migrations()
        except Exception as exc:  # pragma: no cover - surfaced by assertion below
            result["error"] = repr(exc)

    with get_connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        thread = threading.Thread(target=run_migrations, daemon=True)
        thread.start()
        assert started.wait(2)
        thread.join(0.3)
        assert thread.is_alive(), "migration must wait for the advisory lock"
    thread.join(5)
    assert not thread.is_alive()
    assert result == {"version": 4}


def test_v1_database_upgrades_to_v2_preserving_existing_accounts(monkeypatch):
    original = list(migrations.MIGRATIONS)
    v1_only = [item for item in original if item[0] == 1]
    monkeypatch.setattr(migrations, "MIGRATIONS", v1_only)
    assert apply_migrations() == 1
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO accounts (
                username_lower, username, user_id, password_hash,
                password_version, active_sessions, is_demo, created_at
            ) VALUES (
                'legacy_user', 'Legacy_User', 'user_legacy', '$2b$12$legacyhash',
                4, '["legacy-session"]'::jsonb, true, '2026-01-02T03:04:05+00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO accounts (
                username_lower, username, user_id, password_hash,
                password_version, active_sessions, is_demo, created_at
            ) VALUES (
                'legacy_login', 'Legacy_Login', 'user_legacy_login', %s,
                5, '["legacy-login-session"]'::jsonb, false, '2026-01-02T03:04:06+00:00'
            )
            """,
            (bcrypt.hashpw(b"LegacyPass-1", bcrypt.gensalt()).decode("utf-8"),),
        )
        conn.execute(
            "INSERT INTO user_profiles (user_id, profile) "
            "VALUES ('user_legacy', '{\"user_id\": \"user_legacy\"}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO point_libraries (user_id, data) "
            "VALUES ('user_legacy', '{\"points\": []}'::jsonb)"
        )

    monkeypatch.setattr(migrations, "MIGRATIONS", original)
    assert apply_migrations() == 4
    with get_connection() as conn:
        account = conn.execute(
            "SELECT * FROM accounts WHERE user_id = 'user_legacy'"
        ).fetchone()
        assert account["username_lower"] == "legacy_user"
        assert account["username"] == "Legacy_User"
        assert account["password_hash"] == "$2b$12$legacyhash"
        assert account["password_version"] == 4
        assert account["active_sessions"] == ["legacy-session"]
        assert account["is_demo"] is True
        assert account["created_at"].astimezone(timezone.utc).isoformat() == (
            "2026-01-02T03:04:05+00:00"
        )
        assert account["status"] == "active"
        assert account["disabled_at"] is None
        assert account["disabled_reason"] is None
        assert conn.execute(
            "SELECT count(*) AS count FROM account_events"
        ).fetchone()["count"] == 0
        assert conn.execute(
            "SELECT count(*) AS count FROM credit_wallets"
        ).fetchone()["count"] == 0
        assert conn.execute(
            "SELECT count(*) AS count FROM credit_transactions"
        ).fetchone()["count"] == 0
        assert conn.execute(
            "SELECT count(*) AS count FROM user_profiles WHERE user_id = 'user_legacy'"
        ).fetchone()["count"] == 1
        assert conn.execute(
            "SELECT count(*) AS count FROM point_libraries WHERE user_id = 'user_legacy'"
        ).fetchone()["count"] == 1
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        assert versions == [1, 2, 3, 4]

    login = TestClient(app).post(
        "/api/auth/login",
        json={"username": "legacy_login", "password": "LegacyPass-1"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["user_id"] == "user_legacy_login"
    assert login.json()["username"] == "Legacy_Login"

    assert apply_migrations() == 4
    with get_connection() as conn:
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        assert versions == [1, 2, 3, 4]


def test_failed_account_governance_migration_rolls_back_cleanly(monkeypatch):
    original = list(migrations.MIGRATIONS)
    v1_only = [item for item in original if item[0] == 1]
    monkeypatch.setattr(migrations, "MIGRATIONS", v1_only)
    assert apply_migrations() == 1
    broken_v2 = v1_only + [
        (
            2,
            "account_governance",
            [
                "ALTER TABLE accounts ADD COLUMN status text NOT NULL DEFAULT 'active'",
                "CREATE TABLE account_events (id bigserial PRIMARY KEY)",
                "INSERT INTO missing_table_xyz (id) VALUES (1)",
            ],
            None,
        )
    ]
    monkeypatch.setattr(migrations, "MIGRATIONS", broken_v2)
    with pytest.raises(RuntimeError) as info:
        apply_migrations()
    assert str(info.value) == "PostgreSQL migration failed; see server logs for details"
    with get_connection() as conn:
        status_column = conn.execute(
            "SELECT count(*) AS count FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'accounts' "
            "AND column_name = 'status'"
        ).fetchone()["count"]
        assert status_column == 0
        events_table = conn.execute(
            "SELECT to_regclass('public.account_events') AS table_name"
        ).fetchone()["table_name"]
        assert events_table is None
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        assert versions == [1]


def test_failed_migration_rolls_back_new_tables_and_versions(monkeypatch):
    assert apply_migrations() == 4
    broken = list(migrations.MIGRATIONS) + [
        (
            5,
            "broken_migration",
            [
                "CREATE TABLE half_done (id integer PRIMARY KEY)",
                "INSERT INTO missing_table_xyz (id) VALUES (1)",
            ],
            None,
        )
    ]
    monkeypatch.setattr(migrations, "MIGRATIONS", broken)
    with pytest.raises(RuntimeError) as info:
        apply_migrations()
    assert str(info.value) == "PostgreSQL migration failed; see server logs for details"
    with get_connection() as conn:
        half_done = conn.execute(
            "SELECT to_regclass('public.half_done') AS table_name"
        ).fetchone()["table_name"]
        assert half_done is None
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        assert versions == [1, 2, 3, 4]


def test_missing_database_url_fails_fast(monkeypatch):
    close_database()
    monkeypatch.setattr(settings, "FLUXCV_DATABASE_URL", "   ")
    with pytest.raises(RuntimeError) as info:
        apply_migrations()
    message = str(info.value)
    assert message.startswith("FLUXCV_DATABASE_URL is not set")
    assert "postgresql://" not in message
    assert info.value.__cause__ is None


def test_unreachable_database_error_hides_credentials(monkeypatch):
    close_database()
    secret = "super-secret-password-value"
    monkeypatch.setattr(
        settings,
        "FLUXCV_DATABASE_URL",
        f"postgresql://fluxcv:{secret}@127.0.0.1:1/fluxcv_test?connect_timeout=1",
    )
    with pytest.raises(RuntimeError) as info:
        apply_migrations()
    message = str(info.value)
    assert message == (
        "PostgreSQL is not reachable; check FLUXCV_DATABASE_URL and database availability"
    )
    assert secret not in message
    assert "postgresql://" not in message


def test_importing_connection_module_does_not_connect(tmp_path):
    secret = "super-secret-password-value"
    env = _subprocess_env(
        tmp_path,
        {
            "FLUXCV_DATABASE_URL": (
                f"postgresql://fluxcv:{secret}@127.0.0.1:1/fluxcv_test"
            )
        },
    )
    result = subprocess.run(
        [sys.executable, "-c", "import app.db.connection; print('ok')"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"


def test_migrate_cli_reports_version_and_is_idempotent(tmp_path):
    env = _subprocess_env(tmp_path, {"FLUXCV_DATABASE_URL": TEST_DATABASE_URL})
    for _ in range(2):
        result = subprocess.run(
            [sys.executable, "-m", "app.db.migrate"],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "schema version: 4"
        assert result.stderr == ""
    with get_connection() as conn:
        assert conn.execute(
            "SELECT count(*) AS count FROM schema_migrations"
        ).fetchone()["count"] == 4


def test_migrate_cli_missing_url_fails_with_fixed_error(tmp_path):
    env = _subprocess_env(tmp_path)
    started = time.monotonic()
    result = subprocess.run(
        [sys.executable, "-m", "app.db.migrate"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert time.monotonic() - started < 5
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.strip() == (
        "migrate failed: FLUXCV_DATABASE_URL is not set"
    )
    assert "postgresql://" not in result.stderr



def test_v2_database_upgrades_to_v3_preserving_governance_business_and_usage(monkeypatch):
    original = list(migrations.MIGRATIONS)
    v2_only = [item for item in original if item[0] <= 2]
    monkeypatch.setattr(migrations, "MIGRATIONS", v2_only)
    assert apply_migrations() == 2
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO accounts (
                username_lower, username, user_id, password_hash,
                password_version, active_sessions, is_demo, created_at,
                status, disabled_at, disabled_reason
            ) VALUES (
                'legacy_v2', 'Legacy_V2', 'user_legacy_v2', '$2b$12$v2hash',
                3, '["sid-v2"]'::jsonb, false, '2026-01-02T03:04:05+00:00',
                'disabled', '2026-01-03T00:00:00+00:00', 'hold'
            )
            """
        )
        conn.execute(
            "INSERT INTO account_events (user_id, username, action, reason, created_at) "
            "VALUES ('user_legacy_v2', 'Legacy_V2', 'disable', 'hold', "
            "'2026-01-03T00:00:01+00:00')"
        )
        conn.execute(
            """
            INSERT INTO accounts (
                username_lower, username, user_id, password_hash,
                password_version, active_sessions, is_demo, created_at,
                status, disabled_at, disabled_reason
            ) VALUES (
                'legacy_v2_normal', 'Legacy_V2_Normal', 'user_legacy_v2_normal',
                '$2b$12$v2normalhash', 1, '[]'::jsonb, false,
                '2026-01-02T03:04:06+00:00', 'active', NULL, NULL
            )
            """
        )
        conn.execute(
            "INSERT INTO user_profiles (user_id, profile) "
            "VALUES ('user_legacy_v2', '{\"name\": \"Legacy\", \"skills\": [\"Python\"]}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO point_libraries (user_id, data) "
            "VALUES ('user_legacy_v2', '{\"projects\": {\"p1\": {\"points\": []}}}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO resume_snapshots (user_id, data) "
            "VALUES ('user_legacy_v2', '{\"resumes\": {\"r1\": {\"markup\": \"<p>ok</p>\"}}}'::jsonb)"
        )
        conn.execute(
            "INSERT INTO chat_sessions (session_id, data) "
            "VALUES ('session_v2', '[{\"role\": \"user\", \"content\": \"hi\"}]'::jsonb)"
        )
        conn.execute(
            "INSERT INTO llm_usage_events (\"time\", purpose, model, attempts, outcome, "
            "prompt_tokens, completion_tokens, tokens_estimated, total_tokens) "
            "VALUES ('2026-01-02T03:10:11+00:00', 'gap_fill', 'm1', 1, 'success', "
            "3, 4, false, 7)"
        )

    monkeypatch.setattr(migrations, "MIGRATIONS", original)
    assert apply_migrations() == 4
    with get_connection() as conn:
        account = conn.execute(
            "SELECT * FROM accounts WHERE user_id = 'user_legacy_v2'"
        ).fetchone()
        assert account["username"] == "Legacy_V2"
        assert account["password_hash"] == "$2b$12$v2hash"
        assert account["password_version"] == 3
        assert account["is_demo"] is False
        assert account["status"] == "disabled"
        assert account["disabled_reason"] == "hold"
        assert account["active_sessions"] == ["sid-v2"]
        assert conn.execute(
            "SELECT action, reason FROM account_events WHERE user_id = 'user_legacy_v2'"
        ).fetchone() == {"action": "disable", "reason": "hold"}
        assert conn.execute(
            "SELECT profile FROM user_profiles WHERE user_id = 'user_legacy_v2'"
        ).fetchone()["profile"] == {"name": "Legacy", "skills": ["Python"]}
        assert conn.execute(
            "SELECT data FROM point_libraries WHERE user_id = 'user_legacy_v2'"
        ).fetchone()["data"] == {"projects": {"p1": {"points": []}}}
        assert conn.execute(
            "SELECT data FROM resume_snapshots WHERE user_id = 'user_legacy_v2'"
        ).fetchone()["data"] == {"resumes": {"r1": {"markup": "<p>ok</p>"}}}
        assert conn.execute(
            "SELECT data FROM chat_sessions WHERE session_id = 'session_v2'"
        ).fetchone()["data"] == [{"role": "user", "content": "hi"}]
        usage = conn.execute("SELECT * FROM llm_usage_events").fetchone()
        assert usage["purpose"] == "gap_fill"
        assert usage["total_tokens"] == 7
        assert conn.execute(
            "SELECT count(*) AS count FROM credit_wallets"
        ).fetchone()["count"] == 0
        assert conn.execute(
            "SELECT count(*) AS count FROM credit_transactions"
        ).fetchone()["count"] == 0
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        assert versions == [1, 2, 3, 4]

    monkeypatch.setattr(settings, "FLUXCV_SIGNUP_CREDITS", 250)
    assert credits.get_balance("user_legacy_v2_normal") == {
        "balance": 250,
        "exempt": False,
    }
    assert credits.get_balance("user_legacy_v2_normal") == {
        "balance": 250,
        "exempt": False,
    }
    with get_connection() as conn:
        wallet = conn.execute(
            "SELECT user_id, balance FROM credit_wallets"
        ).fetchall()
        assert [(row["user_id"], row["balance"]) for row in wallet] == [
            ("user_legacy_v2_normal", 250)
        ]
        transactions = conn.execute(
            "SELECT user_id, action, delta, balance_after FROM credit_transactions"
        ).fetchall()
        assert [
            (
                row["user_id"],
                row["action"],
                row["delta"],
                row["balance_after"],
            )
            for row in transactions
        ] == [("user_legacy_v2_normal", "signup", 250, 250)]

    assert apply_migrations() == 4
    with get_connection() as conn:
        assert conn.execute(
            "SELECT count(*) AS count FROM accounts"
        ).fetchone()["count"] == 2
        assert conn.execute(
            "SELECT count(*) AS count FROM account_events"
        ).fetchone()["count"] == 1
        assert conn.execute(
            "SELECT count(*) AS count FROM llm_usage_events"
        ).fetchone()["count"] == 1
        assert conn.execute(
            "SELECT count(*) AS count FROM credit_wallets"
        ).fetchone()["count"] == 1
        assert conn.execute(
            "SELECT count(*) AS count FROM credit_transactions"
        ).fetchone()["count"] == 1


def test_failed_credits_billing_migration_rolls_back_cleanly(monkeypatch):
    original = list(migrations.MIGRATIONS)
    v2_only = [item for item in original if item[0] <= 2]
    monkeypatch.setattr(migrations, "MIGRATIONS", v2_only)
    assert apply_migrations() == 2
    broken_v3 = v2_only + [
        (
            3,
            "credits_billing",
            [
                "CREATE TABLE credit_wallets (user_id text PRIMARY KEY)",
                "CREATE TABLE credit_transactions (id bigserial PRIMARY KEY)",
                "INSERT INTO missing_table_xyz (id) VALUES (1)",
            ],
            None,
        )
    ]
    monkeypatch.setattr(migrations, "MIGRATIONS", broken_v3)
    with pytest.raises(RuntimeError) as info:
        apply_migrations()
    assert str(info.value) == "PostgreSQL migration failed; see server logs for details"
    with get_connection() as conn:
        for table in ("credit_wallets", "credit_transactions"):
            found = conn.execute(
                "SELECT to_regclass(%s) AS table_name", (f"public.{table}",)
            ).fetchone()["table_name"]
            assert found is None
        versions = [
            row["version"]
            for row in conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        assert versions == [1, 2]


def test_credit_transaction_constraints_reject_invalid_rows():
    assert apply_migrations() == 4
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO accounts (username_lower, username, user_id, password_hash, created_at) "
            "VALUES ('credit_user', 'Credit_User', 'user_credit', 'hash', now())"
        )
        conn.execute(
            "INSERT INTO credit_wallets (user_id, balance) VALUES ('user_credit', 5)"
        )
        with pytest.raises(Exception) as zero_info:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO credit_transactions "
                    "(user_id, action, delta, balance_after) "
                    "VALUES ('user_credit', 'usage', 0, 5)"
                )
        assert "credit_transactions_delta_check" in str(zero_info.value)
        with pytest.raises(Exception) as action_info:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO credit_transactions "
                    "(user_id, action, delta, balance_after) "
                    "VALUES ('user_credit', 'refund', 1, 6)"
                )
        assert "credit_transactions_action_check" in str(action_info.value)
        conn.execute(
            "INSERT INTO credit_transactions "
            "(user_id, action, delta, balance_after, usage_event_id) "
            "VALUES ('user_credit', 'usage', -1, 4, 101)"
        )
        with pytest.raises(Exception) as dup_info:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO credit_transactions "
                    "(user_id, action, delta, balance_after, usage_event_id) "
                    "VALUES ('user_credit', 'usage', -1, 3, 101)"
                )
        assert "credit_transactions_usage_event_id_key" in str(dup_info.value)
        conn.execute(
            "INSERT INTO credit_transactions "
            "(user_id, action, delta, balance_after, usage_event_id) "
            "VALUES ('user_credit', 'signup', 5, 5, NULL)"
        )
        conn.execute(
            "INSERT INTO credit_transactions "
            "(user_id, action, delta, balance_after, usage_event_id) "
            "VALUES ('user_credit', 'admin_adjust', 1, 6, NULL)"
        )


def test_account_unique_constraints_reject_duplicate_keys():
    assert apply_migrations() == 4
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO accounts (username_lower, username, user_id, password_hash, created_at) "
            "VALUES ('dup_user', 'Dup_User', 'user_dup', 'hash', now())"
        )
        with pytest.raises(Exception) as username_info:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO accounts (username_lower, username, user_id, password_hash, created_at) "
                    "VALUES ('dup_user', 'Dup_Other', 'user_dup_other', 'hash', now())"
                )
        assert "accounts_pkey" in str(username_info.value)
        with pytest.raises(Exception) as user_id_info:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO accounts (username_lower, username, user_id, password_hash, created_at) "
                    "VALUES ('other_user', 'Other_User', 'user_dup', 'hash', now())"
                )
        assert "accounts_user_id_key" in str(user_id_info.value)
        assert conn.execute(
            "SELECT count(*) AS count FROM accounts"
        ).fetchone()["count"] == 1
