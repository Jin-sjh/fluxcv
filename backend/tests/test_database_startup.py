"""导入不连库；迁移与演示数据 seed 是显式操作。"""

import json
import os
import subprocess
import sys
from pathlib import Path

import conftest
from db_helpers import profile_documents

BACKEND_DIR = Path(__file__).resolve().parent.parent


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
    assert result.stdout.strip().splitlines()[-1] == "1 1 1"
    combined = result.stdout + result.stderr
    assert "postgresql://" not in combined
    assert set(profile_documents()) == {"user_demo_001"}
