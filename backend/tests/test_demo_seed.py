"""Demo seed whitelist, idempotency, id resolution and CLI contract."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import settings
from app.db.migrations import apply_migrations
from app.db.seed import DEMO_PROFILE_FILES, seed_demo_data
from db_helpers import profile_documents
from app.db.connection import get_connection

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DATA_DIR = BACKEND_DIR / "data"
APP_DIR = BACKEND_DIR / "app"


def _copy_demo_source(tmp_path: Path) -> Path:
    source = tmp_path / "seed-source"
    source.mkdir()
    for name in (
        "chat_sessions.json",
        "user_demo_001.json",
        "user_demo_002.json",
        "user_demo_003.json",
        "user_demo_showcase.json",
        "user_fullstack_001.json",
        "user_foauujth.json",
    ):
        shutil.copyfile(REPO_DATA_DIR / name, source / name)
    return source


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _subprocess_env(tmp_path: Path, source: Path, extra: dict = None) -> dict:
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
    env["DATA_DIR"] = str(source)
    env.update(extra or {})
    return env


def test_seed_imports_demo_profiles_and_chat_sessions_without_touching_source(tmp_path):
    source = _copy_demo_source(tmp_path)
    before = {path.name: path.read_bytes() for path in source.iterdir()}

    result = seed_demo_data(source)

    assert result == {
        "profiles_inserted": 6,
        "profiles_skipped": 0,
        "chat_sessions_inserted": 4,
    }
    documents = profile_documents()
    assert set(documents) == {
        "user_demo_001",
        "user_demo_002",
        "user_demo_003",
        "user_demo_showcase",
        "user_fullstack_001",
        "user_foauujth",
    }
    assert documents["user_demo_showcase"]["user_id"] == "user_demo_showcase"
    with get_connection() as conn:
        sessions = conn.execute(
            "SELECT session_id, data FROM chat_sessions ORDER BY session_id"
        ).fetchall()
    assert {row["session_id"] for row in sessions} == {
        "user_4b59c446",
        "user_demo_001",
        "user_demo_002",
        "user_demo_003",
    }
    assert all(isinstance(row["data"], list) for row in sessions)
    assert {path.name: path.read_bytes() for path in source.iterdir()} == before


def test_seed_without_argument_uses_settings_data_dir(tmp_path, monkeypatch):
    source = _copy_demo_source(tmp_path)
    monkeypatch.setattr(settings, "DATA_DIR", source)

    result = seed_demo_data()

    assert result == {
        "profiles_inserted": 6,
        "profiles_skipped": 0,
        "chat_sessions_inserted": 4,
    }
    assert set(profile_documents()) == {
        "user_demo_001",
        "user_demo_002",
        "user_demo_003",
        "user_demo_showcase",
        "user_fullstack_001",
        "user_foauujth",
    }


def test_repeated_seed_inserts_nothing_and_keeps_modified_profile(tmp_path):
    source = _copy_demo_source(tmp_path)
    assert seed_demo_data(source)["profiles_inserted"] == 6
    with get_connection() as conn:
        conn.execute(
            "UPDATE user_profiles SET profile = jsonb_set("
            "profile, '{name}', '\"Changed\"'::jsonb) "
            "WHERE user_id = 'user_demo_001'"
        )

    result = seed_demo_data(source)

    assert result == {
        "profiles_inserted": 0,
        "profiles_skipped": 6,
        "chat_sessions_inserted": 0,
    }
    assert profile_documents()["user_demo_001"]["name"] == "Changed"


def test_seed_ignores_non_whitelisted_files_and_directories(tmp_path):
    source = tmp_path / "data"
    _write_json(
        source / "user_demo_001.json",
        {"user_id": "user_demo_001", "user_profile": {"basic_info": {"name": "Demo"}}},
    )
    _write_json(
        source / "user_extra.json",
        {"user_id": "user_extra", "user_profile": {"basic_info": {"name": "Extra"}}},
    )
    _write_json(
        source / "accounts.json",
        {"alice": {"username": "alice", "user_id": "user_alice"}},
    )
    _write_json(
        source / "point_library" / "user_demo_001.json",
        {"user_id": "user_demo_001", "points": []},
    )
    _write_json(
        source / "resumes" / "user_demo_001.json",
        {"user_id": "user_demo_001"},
    )
    (source / "llm_usage.jsonl").write_text("{}\n", encoding="utf-8")
    _write_json(source / "chat_sessions.json", {"session_a": [{"role": "user"}]})
    before_files = {
        path.relative_to(source).as_posix(): path.read_bytes()
        for path in source.rglob("*")
        if path.is_file()
    }

    assert apply_migrations() == 3
    result = seed_demo_data(source)

    assert result["profiles_inserted"] == 1
    assert set(profile_documents()) == {"user_demo_001"}
    with get_connection() as conn:
        counts = {
            row["session_id"]
            for row in conn.execute("SELECT session_id FROM chat_sessions").fetchall()
        }
        legacy_tables = (
            "accounts",
            "account_events",
            "credit_wallets",
            "credit_transactions",
            "point_libraries",
            "point_library_backups",
            "resume_snapshots",
            "llm_usage_events",
        )
        for table in legacy_tables:
            assert conn.execute(
                f"SELECT count(*) AS count FROM {table}"
            ).fetchone()["count"] == 0, table
    after_files = {
        path.relative_to(source).as_posix(): path.read_bytes()
        for path in source.rglob("*")
        if path.is_file()
    }
    assert after_files == before_files
    assert counts == {"session_a"}


def test_seed_resolves_user_id_in_order_top_nested_then_filename(tmp_path):
    source = tmp_path / "data"
    _write_json(
        source / "user_demo_top.json",
        {
            "user_id": "user_from_top",
            "user_profile": {"user_id": "user_from_nested"},
        },
    )
    _write_json(
        source / "user_demo_nested.json",
        {"user_profile": {"user_id": "user_from_nested"}},
    )
    _write_json(
        source / "user_demo_stem.json",
        {"user_profile": {"basic_info": {"name": "Stem"}}},
    )
    _write_json(
        source / "user_demo_bad.json",
        {"user_id": "../escape", "user_profile": {}},
    )

    result = seed_demo_data(source)

    assert result["profiles_inserted"] == 3
    assert result["profiles_skipped"] == 1
    assert set(profile_documents()) == {
        "user_from_top",
        "user_from_nested",
        "user_demo_stem",
    }


def test_seed_skips_invalid_files_and_warns_without_stopping(tmp_path, caplog):
    source = tmp_path / "data"
    (source / "point").mkdir(parents=True)
    (source / "user_demo_broken.json").write_text("{not json", encoding="utf-8")
    _write_json(source / "user_demo_list.json", ["not", "an", "object"])
    _write_json(
        source / "user_demo_good.json",
        {"user_id": "user_demo_good", "user_profile": {"basic_info": {"name": "Good"}}},
    )

    with caplog.at_level("WARNING"):
        result = seed_demo_data(source)

    assert result["profiles_inserted"] == 1
    assert result["profiles_skipped"] == 2
    assert set(profile_documents()) == {"user_demo_good"}
    assert "user_demo_broken.json" in caplog.text


def test_seed_missing_source_directory_raises_fixed_error(tmp_path):
    with pytest.raises(RuntimeError) as info:
        seed_demo_data(tmp_path / "missing")
    assert str(info.value) == "data directory not found"


def test_seed_cli_prints_counts_and_is_idempotent(tmp_path):
    source = _copy_demo_source(tmp_path)
    env = _subprocess_env(
        tmp_path,
        source,
        {"FLUXCV_DATABASE_URL": os.environ["FLUXCV_TEST_DATABASE_URL"]},
    )
    first = subprocess.run(
        [sys.executable, "-m", "app.db.seed"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert first.returncode == 0, first.stderr
    assert first.stdout.strip() == (
        "profiles inserted=6 skipped=0 chat_sessions inserted=4"
    )
    assert first.stderr == ""
    second = subprocess.run(
        [sys.executable, "-m", "app.db.seed"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert second.returncode == 0, second.stderr
    assert second.stdout.strip() == (
        "profiles inserted=0 skipped=6 chat_sessions inserted=0"
    )


def test_seed_cli_missing_url_and_missing_source_fail_safely(tmp_path):
    source = tmp_path / "data"
    source.mkdir()
    env = _subprocess_env(tmp_path, source)
    missing_url = subprocess.run(
        [sys.executable, "-m", "app.db.seed"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert missing_url.returncode == 1
    assert missing_url.stdout == ""
    assert missing_url.stderr.strip() == (
        "seed failed: FLUXCV_DATABASE_URL is not set"
    )
    assert "postgresql://" not in missing_url.stderr

    env_missing_source = _subprocess_env(
        tmp_path,
        tmp_path / "missing-source",
        {"FLUXCV_DATABASE_URL": os.environ["FLUXCV_TEST_DATABASE_URL"]},
    )
    missing_source = subprocess.run(
        [sys.executable, "-m", "app.db.seed"],
        cwd=BACKEND_DIR,
        env=env_missing_source,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert missing_source.returncode == 1
    assert missing_source.stdout == ""
    assert missing_source.stderr.strip() == "seed failed: data directory not found"
    assert "postgresql://" not in missing_source.stderr


def test_seed_module_whitelist_and_import_boundaries_are_static():
    assert len(DEMO_PROFILE_FILES) == 3
    source = (BACKEND_DIR / "app" / "db" / "seed.py").read_text(encoding="utf-8")
    forbidden = re.compile(
        r"^\s*(?:from|import)\s+(?:app\.)?(?:database|services|modules|routes)\b",
        re.MULTILINE,
    )
    assert not forbidden.search(source)
    pattern = re.compile(r"^\s*(?:from|import)\s+psycopg(?:_pool|\.|\s|$)", re.MULTILINE)
    offenders = {
        path.relative_to(APP_DIR).as_posix()
        for path in APP_DIR.rglob("*.py")
        if pattern.search(path.read_text(encoding="utf-8"))
    }
    assert offenders == {"db/connection.py"}
