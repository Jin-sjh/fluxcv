"""导入不连库；迁移与演示数据 seed 是显式操作。"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import conftest
from app.config import settings
from app.db import connection as db_connection
from app.db.connection import get_connection
from app.main import app
from db_helpers import profile_documents

BACKEND_DIR = Path(__file__).resolve().parent.parent

_STARTUP_FAILURE_SCRIPT = (
    "import sys\n"
    "from fastapi.testclient import TestClient\n"
    "from app.main import app\n"
    "try:\n"
    "    with TestClient(app):\n"
    "        pass\n"
    "except Exception as exc:\n"
    "    print(f'startup failed: {type(exc).__name__}: {exc}', file=sys.stderr)\n"
    "    raise SystemExit(7)\n"
    "print('startup-ok')\n"
)


def _subprocess_env(tmp_path, **overrides):
    env = os.environ.copy()
    for key in (
        "FLUXCV_DATABASE_URL",
        "FLUXCV_TEST_DATABASE_URL",
        "FLUXCV_SEED_DEMO_DATA",
        "DATA_DIR",
        "FLUXCV_ENV_FILE",
        "PYTHONPATH",
    ):
        env.pop(key, None)
    env_file = tmp_path / "empty.env"
    env_file.write_text("", encoding="utf-8")
    env["FLUXCV_ENV_FILE"] = str(env_file)
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env.update(overrides)
    return env


def _run(code, env, timeout=60):
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def test_import_without_database_url_does_not_connect_or_scan_files(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "user_alice.json").write_text(
        json.dumps({
            "user_id": "alice",
            "user_profile": {
                "basic_info": {"name": "Alice", "phone": "", "email": ""},
                "education": [],
                "skills": [],
                "honors": [],
                "default_scenario": "social",
            },
        }),
        encoding="utf-8",
    )
    env = _subprocess_env(
        tmp_path,
        DATA_DIR=str(data_dir),
        FLUXCV_SEED_DEMO_DATA="false",
    )

    result = _run("import app.database, app.main; print('imported-ok')", env)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "imported-ok"
    combined = result.stdout + result.stderr
    assert "FLUXCV_DATABASE_URL is not set" not in combined
    assert "PostgreSQL is not reachable" not in combined
    assert sorted(path.name for path in data_dir.iterdir()) == ["user_alice.json"]


def test_import_with_unreachable_database_url_does_not_connect(tmp_path):
    env = _subprocess_env(
        tmp_path,
        DATA_DIR=str(tmp_path / "data"),
        FLUXCV_SEED_DEMO_DATA="false",
        FLUXCV_DATABASE_URL="postgresql://user:secret-value@127.0.0.1:1/fluxcv",
    )

    result = _run(
        "import app.database, app.main; from app.database import DATA_DIR; "
        "print('lazy-import-ok')",
        env,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "lazy-import-ok"
    combined = result.stdout + result.stderr
    assert "PostgreSQL is not reachable" not in combined
    assert "secret-value" not in combined
    assert "postgresql://" not in combined


def test_migrations_and_seed_are_explicit_operations(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "user_demo_001.json").write_text(
        json.dumps({
            "user_id": "user_demo_001",
            "user_profile": {
                "basic_info": {"name": "Demo", "phone": "", "email": ""},
                "education": [],
                "skills": [],
                "honors": [],
            },
        }),
        encoding="utf-8",
    )
    (data_dir / "chat_sessions.json").write_text(
        json.dumps({"user_demo_001": [{"role": "user", "content": "hi"}]}),
        encoding="utf-8",
    )
    env = _subprocess_env(
        tmp_path,
        DATA_DIR=str(data_dir),
        FLUXCV_DATABASE_URL=conftest.TEST_DATABASE_URL,
        FLUXCV_SEED_DEMO_DATA="false",
    )

    result = _run(
        "from app.db.migrations import apply_migrations; "
        "from app.db.seed import seed_demo_data; "
        "from app.db.connection import close_database; "
        "version = apply_migrations(); "
        "result = seed_demo_data(); "
        "close_database(); "
        "print(version, result['profiles_inserted'], "
        "result['chat_sessions_inserted'])",
        env,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "4 1 1"
    combined = result.stdout + result.stderr
    assert "postgresql://" not in combined
    assert set(profile_documents()) == {"user_demo_001"}


def _write_startup_data_dir(tmp_path):
    data_dir = tmp_path / "startup-data"
    data_dir.mkdir()
    (data_dir / "user_demo_001.json").write_text(
        json.dumps({
            "user_id": "user_demo_001",
            "user_profile": {
                "basic_info": {"name": "Demo", "phone": "", "email": ""},
                "education": [],
                "skills": [],
                "honors": [],
            },
        }),
        encoding="utf-8",
    )
    (data_dir / "user_extra.json").write_text(
        json.dumps({
            "user_id": "user_extra",
            "user_profile": {"basic_info": {"name": "Extra", "phone": "", "email": ""}},
        }),
        encoding="utf-8",
    )
    (data_dir / "chat_sessions.json").write_text(
        json.dumps({"user_demo_001": [{"role": "user", "content": "hi"}]}),
        encoding="utf-8",
    )
    return data_dir


def test_lifespan_defaults_to_migration_without_seed_and_closes_pool(
    tmp_path, monkeypatch
):
    data_dir = _write_startup_data_dir(tmp_path)
    monkeypatch.setattr(settings, "DATA_DIR", data_dir)
    monkeypatch.setattr(settings, "FLUXCV_SEED_DEMO_DATA", False)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", False)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert profile_documents() == {}
        with get_connection() as connection:
            session_count = connection.execute(
                "SELECT count(*) AS count FROM chat_sessions"
            ).fetchone()["count"]
        assert session_count == 0
        assert db_connection._pool is not None

    # Lifespan shutdown closes the singleton pool.
    assert db_connection._pool is None

    # The next request that needs the database rebuilds the pool transparently.
    raw_client = TestClient(
        app, headers={"X-Admin-Token": conftest.TEST_ADMIN_TOKEN}
    )
    response = raw_client.get("/api/profiles")
    assert response.status_code == 200, response.text
    assert db_connection._pool is not None
    with get_connection() as connection:
        versions = [
            row["version"]
            for row in connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
    assert versions == [1, 2, 3, 4]


def test_lifespan_seeds_whitelisted_demo_data_when_enabled(tmp_path, monkeypatch):
    data_dir = _write_startup_data_dir(tmp_path)
    monkeypatch.setattr(settings, "DATA_DIR", data_dir)
    monkeypatch.setattr(settings, "FLUXCV_SEED_DEMO_DATA", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", False)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert set(profile_documents()) == {"user_demo_001"}
        with get_connection() as connection:
            sessions = connection.execute(
                "SELECT session_id FROM chat_sessions ORDER BY session_id"
            ).fetchall()
        assert [row["session_id"] for row in sessions] == ["user_demo_001"]

    assert db_connection._pool is None
    # A second startup is idempotent: the same rows remain and no duplicates appear.
    with TestClient(app):
        assert set(profile_documents()) == {"user_demo_001"}
        with get_connection() as connection:
            session_count = connection.execute(
                "SELECT count(*) AS count FROM chat_sessions"
            ).fetchone()["count"]
        assert session_count == 1
    assert db_connection._pool is None


def test_startup_fails_fast_without_database_url_and_logs_no_connection_string(
    tmp_path,
):
    env = _subprocess_env(
        tmp_path,
        DATA_DIR=str(tmp_path / "data"),
        FLUXCV_SEED_DEMO_DATA="false",
    )

    result = _run(_STARTUP_FAILURE_SCRIPT, env, timeout=30)

    assert result.returncode == 7
    assert "startup failed: RuntimeError: FLUXCV_DATABASE_URL is not set" in result.stderr
    assert "startup-ok" not in result.stdout
    combined = result.stdout + result.stderr
    assert "postgresql://" not in combined
    assert "secret-value" not in combined


def test_startup_fails_fast_when_database_is_unreachable_and_logs_no_secret(
    tmp_path,
):
    env = _subprocess_env(
        tmp_path,
        DATA_DIR=str(tmp_path / "data"),
        FLUXCV_SEED_DEMO_DATA="false",
        FLUXCV_DATABASE_URL="postgresql://user:secret-value@127.0.0.1:1/fluxcv",
    )

    started = time.monotonic()
    result = _run(_STARTUP_FAILURE_SCRIPT, env, timeout=30)
    elapsed = time.monotonic() - started

    assert result.returncode == 7
    assert "startup failed: RuntimeError: PostgreSQL is not reachable" in result.stderr
    assert "startup-ok" not in result.stdout
    assert elapsed < 20
    combined = result.stdout + result.stderr
    assert "postgresql://" not in combined
    assert "secret-value" not in combined
    assert "Traceback" not in combined
