"""Tests for tools/backup-db.sh and tools/restore-db.sh.

Pure script-contract cases use controlled fake tools on PATH. Real
backup/restore round-trips run against the configured test PostgreSQL instance
when PostgreSQL 18 client tools are available; otherwise those cases skip with
an explicit reason (never a fake pass).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
import pytest
from psycopg.rows import dict_row

import conftest
from app.db.connection import get_connection, jsonb

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKUP_DB_SCRIPT = REPO_ROOT / "tools" / "backup-db.sh"
RESTORE_DB_SCRIPT = REPO_ROOT / "tools" / "restore-db.sh"

PG_ENV_VARS = {
    "pg_dump": "PG_DUMP",
    "pg_restore": "PG_RESTORE",
    "psql": "PSQL",
}
SNAPSHOT_TABLES = (
    "accounts",
    "user_profiles",
    "point_libraries",
    "point_library_backups",
    "resume_snapshots",
    "chat_sessions",
    "llm_usage_events",
    "schema_migrations",
)


def _find_bash() -> str:
    override = os.environ.get("FLUXCV_TEST_BASH")
    candidates = []
    if override:
        candidates.append(override)
    git = shutil.which("git")
    if git:
        git_root = Path(git).resolve().parent.parent
        candidates.extend(
            [
                str(git_root / "usr" / "bin" / "bash.exe"),
                str(git_root / "bin" / "bash.exe"),
            ]
        )
    if os.name != "nt":
        candidates.extend(["/bin/bash", "/usr/bin/bash"])
    for name in ("bash", "sh"):
        found = shutil.which(name)
        if found:
            candidates.append(found)

    seen = set()
    for candidate in candidates:
        if candidate in seen or not Path(candidate).is_file():
            continue
        seen.add(candidate)
        try:
            probe = subprocess.run(
                [candidate, "-c", "printf bash-ok"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0 and probe.stdout.strip() == "bash-ok":
            return candidate
    raise RuntimeError(
        "No working bash found for script tests (set FLUXCV_TEST_BASH)"
    )


def _bash() -> str:
    if not hasattr(_bash, "_cached"):
        _bash._cached = _find_bash()
    return _bash._cached


def _bash_utils_dir() -> Path:
    return Path(_bash()).resolve().parent


def _base_env(path_dirs, extra=None, keep_pg_overrides=False):
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("FLUXCV_") or key.startswith("POSTGRES_") or key in (
            "PG_DUMP",
            "PG_RESTORE",
            "PSQL",
        ):
            env.pop(key, None)
    if keep_pg_overrides:
        for key in PG_ENV_VARS.values():
            if key in os.environ:
                env[key] = os.environ[key]
    env["PATH"] = os.pathsep.join(str(Path(item)) for item in path_dirs)
    env["PYTHONIOENCODING"] = "utf-8"
    if extra:
        env.update(extra)
    return env


def _write_tool(directory: Path, name: str, body: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8", newline="\n")
    path.chmod(0o755)
    return path


def _run_script(script: Path, args, env):
    assert script.is_file(), f"script missing: {script}"
    command = [_bash(), script.as_posix(), *[str(arg) for arg in args]]
    return subprocess.run(
        command,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _write_checksum(path: Path, digest: str | None = None) -> Path:
    value = digest if digest is not None else _sha256_file(path)
    checksum_path = Path(str(path) + ".sha256")
    checksum_path.write_text(f"{value}  {path.name}\n", encoding="utf-8")
    return checksum_path


def _resolve_pg_tool(name: str):
    env_var = PG_ENV_VARS[name]
    configured = os.environ.get(env_var)
    if configured:
        if Path(configured).is_file():
            return configured
        return shutil.which(configured)
    return shutil.which(name)


def _require_pg18_tools() -> dict:
    resolved = {}
    for name, env_var in PG_ENV_VARS.items():
        exe = _resolve_pg_tool(name)
        if not exe:
            pytest.skip(
                f"PostgreSQL 18 client tool not available: {name} not found "
                f"(place PG 18 bin on PATH or set {env_var})"
            )
        result = subprocess.run(
            [exe, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        version_text = (result.stdout or result.stderr).strip()
        match = re.search(r"(\d+)", result.stdout or "")
        if result.returncode != 0 or not match:
            pytest.skip(
                f"PostgreSQL 18 client tool version unavailable for {name}: "
                f"{version_text or 'no output'}"
            )
        if int(match.group(1)) < 18:
            pytest.skip(
                f"PostgreSQL 18 client tools required; {name} reports "
                f"{version_text!r}"
            )
        resolved[name] = exe
    return resolved


def _pg_path_dirs(tools: dict):
    dirs = []
    for exe in tools.values():
        parent = Path(exe).resolve().parent
        if parent not in dirs:
            dirs.append(parent)
    return dirs


def _real_env(tools: dict, extra=None):
    path_dirs = [*_pg_path_dirs(tools), _bash_utils_dir()]
    deduped = []
    for item in path_dirs:
        if item not in deduped:
            deduped.append(item)
    return _base_env(
        deduped,
        extra=extra,
        keep_pg_overrides=bool(any(os.environ.get(k) for k in PG_ENV_VARS.values())),
    )


def _url_for_database(url: str, database: str) -> str:
    parts = urlsplit(url)
    return urlunsplit(
        (parts.scheme, parts.netloc, "/" + database, parts.query, parts.fragment)
    )


def _url_with_password(url: str, password: str) -> str:
    parts = urlsplit(url)
    username = parts.username or ""
    host = parts.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    userinfo = f"{quote(username, safe='')}:{quote(password, safe='')}"
    netloc = f"{userinfo}@{host}"
    if parts.port is not None:
        netloc += f":{parts.port}"
    return urlunsplit(
        (parts.scheme, netloc, parts.path, parts.query, parts.fragment)
    )


def _script_url_and_password(url: str):
    existing = urlsplit(url).password
    if existing:
        return url, existing
    secret = "super-secret-backup-pass"
    return _url_with_password(url, secret), secret


def _url_password(url: str) -> str:
    return urlsplit(url).password or ""


def _psql_exec(psql_exe: str, url: str, sql: str, tuples: bool = False):
    command = [psql_exe, url, "-X", "-v", "ON_ERROR_STOP=1"]
    command.append("-Atc" if tuples else "-c")
    command.append(sql)
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )


@contextmanager
def _temporary_database(tools: dict, prefix: str = "fluxcv_test_restore"):
    admin_url = _url_for_database(conftest.TEST_DATABASE_URL, "postgres")
    database = f"{prefix}_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    created = _psql_exec(
        tools["psql"], admin_url, f'CREATE DATABASE "{database}"'
    )
    assert created.returncode == 0, (
        f"CREATE DATABASE failed: {created.stderr.strip()}"
    )
    try:
        yield database, _url_for_database(conftest.TEST_DATABASE_URL, database)
    finally:
        dropped = _psql_exec(
            tools["psql"],
            admin_url,
            f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)',
        )
        assert dropped.returncode == 0, (
            f"DROP DATABASE failed: {dropped.stderr.strip()}"
        )


def _assert_no_leak(output: str, *secrets: str) -> None:
    assert "postgresql://" not in output
    for secret in secrets:
        if secret:
            assert secret not in output


def _assert_no_temp_files(directory: Path) -> None:
    leftovers = [
        path.name for path in directory.iterdir() if ".tmp." in path.name
    ]
    assert leftovers == []


# ---------------------------------------------------------------------------
# backup-db.sh contract tests (no real PostgreSQL tools needed)
# ---------------------------------------------------------------------------


def test_backup_db_rejects_extra_arguments(tmp_path):
    empty_path = tmp_path / "empty-path"
    empty_path.mkdir()
    env = _base_env([empty_path])
    result = _run_script(
        BACKUP_DB_SCRIPT,
        [tmp_path / "a", tmp_path / "b"],
        env,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert "usage:" in result.stderr


def test_backup_db_reports_compose_unavailable_without_url_or_docker(tmp_path):
    empty_path = tmp_path / "empty-path"
    empty_path.mkdir()
    env = _base_env([empty_path])

    result = _run_script(BACKUP_DB_SCRIPT, [], env)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith("backup-db:")
    assert "connection string not set and compose unavailable" in result.stderr
    _assert_no_leak(result.stdout + result.stderr)


def test_backup_db_compose_failure_is_sanitized(tmp_path):
    fake_bin = tmp_path / "fake-bin"
    _write_tool(
        fake_bin,
        "docker",
        'echo "docker error: postgresql://fluxcv:compose-secret-pass@postgres:5432/fluxcv" >&2\n'
        "exit 1\n",
    )
    backup_dir = tmp_path / "backups"
    env = _base_env(
        [fake_bin, _bash_utils_dir()],
        extra={
            "POSTGRES_PASSWORD": "compose-secret-pass",
        },
    )

    result = _run_script(BACKUP_DB_SCRIPT, [backup_dir.as_posix()], env)

    assert result.returncode == 1
    assert result.stdout == ""
    assert "backup-db:" in result.stderr
    assert "pg_dump failed" in result.stderr
    _assert_no_leak(result.stdout + result.stderr, "compose-secret-pass")
    assert not backup_dir.exists() or list(backup_dir.iterdir()) == []


@pytest.mark.parametrize("existing_kind", ["dump", "checksum"])
def test_backup_db_refuses_to_overwrite_existing_archive(tmp_path, existing_kind):
    fake_bin = tmp_path / "fake-bin"
    _write_tool(fake_bin, "date", "printf '20260102T030405Z\\n'\n")
    marker = tmp_path / "pg_dump-called"
    _write_tool(
        fake_bin,
        "pg_dump",
        f'printf invoked > "{marker.as_posix()}"\nexit 0\n',
    )
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    archive_path = backup_dir / "fluxcv-db-20260102T030405Z.dump"
    if existing_kind == "dump":
        archive_path.write_bytes(b"existing dump")
    else:
        Path(str(archive_path) + ".sha256").write_text(
            "abc  fluxcv-db-20260102T030405Z.dump\n", encoding="utf-8"
        )
    before = {path.name for path in backup_dir.iterdir()}
    env = _base_env(
        [fake_bin, _bash_utils_dir()],
        extra={
            "FLUXCV_DATABASE_URL": "postgresql://user:super-secret-backup-pass@127.0.0.1:1/fluxcv"
        },
    )

    result = _run_script(BACKUP_DB_SCRIPT, [backup_dir.as_posix()], env)

    assert result.returncode == 1
    assert result.stdout == ""
    assert "backup-db:" in result.stderr
    assert "archive already exists" in result.stderr
    assert not marker.exists()
    assert {path.name for path in backup_dir.iterdir()} == before
    _assert_no_temp_files(backup_dir)
    _assert_no_leak(result.stdout + result.stderr, "super-secret-backup-pass")


def test_backup_db_cleans_temp_file_and_sanitizes_pg_dump_failure(tmp_path):
    fake_bin = tmp_path / "fake-bin"
    _write_tool(
        fake_bin,
        "pg_dump",
        'file=""\n'
        'while [ "$#" -gt 0 ]; do\n'
        '  case "$1" in\n'
        '    --file) shift; file="$1" ;;\n'
        "  esac\n"
        "  shift\n"
        "done\n"
        'if [ -n "$file" ]; then printf "partial-dump" > "$file"; fi\n'
        'echo "pg_dump: error: connection to postgresql://user:super-secret-backup-pass@127.0.0.1:1/fluxcv" >&2\n'
        "exit 1\n",
    )
    backup_dir = tmp_path / "backups"
    env = _base_env(
        [fake_bin, _bash_utils_dir()],
        extra={
            "FLUXCV_DATABASE_URL": "postgresql://user:super-secret-backup-pass@127.0.0.1:1/fluxcv"
        },
    )

    result = _run_script(BACKUP_DB_SCRIPT, [backup_dir.as_posix()], env)

    assert result.returncode == 1
    assert result.stdout == ""
    assert "backup-db:" in result.stderr
    assert "pg_dump failed" in result.stderr
    _assert_no_leak(result.stdout + result.stderr, "super-secret-backup-pass")
    assert backup_dir.is_dir()
    assert list(backup_dir.iterdir()) == []


def test_backup_db_compose_mode_pipes_docker_stdout_without_password(tmp_path):
    fake_bin = tmp_path / "fake-bin"
    log_path = tmp_path / "docker-args.log"
    _write_tool(
        fake_bin,
        "date",
        "printf '20260102T030405Z\\n'\n",
    )
    _write_tool(
        fake_bin,
        "docker",
        f'printf "ARG:%s\\n" "$@" > "{log_path.as_posix()}"\n'
        'printf "PWD:%s\\n" "$PWD" >> '
        f'"{log_path.as_posix()}"\n'
        'printf "fake-compose-dump-payload\\n"\n'
        "exit 0\n",
    )
    backup_dir = tmp_path / "backups"
    env = _base_env(
        [fake_bin, _bash_utils_dir()],
        extra={
            "POSTGRES_PASSWORD": "compose-secret-pass",
            "POSTGRES_USER": "fluxcv",
            "POSTGRES_DB": "fluxcv",
        },
    )

    result = _run_script(BACKUP_DB_SCRIPT, [backup_dir.as_posix()], env)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    _assert_no_leak(result.stdout, "compose-secret-pass")

    archive_path = backup_dir / "fluxcv-db-20260102T030405Z.dump"
    checksum_path = Path(str(archive_path) + ".sha256")
    assert archive_path.read_bytes() == b"fake-compose-dump-payload\n"
    assert checksum_path.read_text(encoding="utf-8") == (
        f"{_sha256_file(archive_path)}  {archive_path.name}\n"
    )
    assert archive_path.as_posix() in result.stdout.replace("\\", "/")
    assert checksum_path.as_posix() in result.stdout.replace("\\", "/")
    assert sorted(path.name for path in backup_dir.iterdir()) == sorted(
        [archive_path.name, checksum_path.name]
    )
    _assert_no_temp_files(backup_dir)

    log_text = log_path.read_text(encoding="utf-8")
    lines = log_text.splitlines()
    assert "ARG:compose" in lines
    assert "ARG:exec" in lines
    assert "ARG:-T" in lines
    assert "ARG:postgres" in lines
    assert "ARG:sh" in lines
    assert "ARG:-c" in lines
    assert any(
        line.startswith("ARG:pg_dump ") and "--format=custom" in line
        for line in lines
    )
    assert "compose-secret-pass" not in log_text
    assert "postgresql://" not in log_text


# ---------------------------------------------------------------------------
# Real PostgreSQL 18 client round-trips (skip explicitly when unavailable)
# ---------------------------------------------------------------------------


def test_backup_db_real_pg_dump_produces_verified_archive(tmp_path):
    tools = _require_pg18_tools()
    source_url, secret = _script_url_and_password(conftest.TEST_DATABASE_URL)
    backup_dir = tmp_path / "backups"
    env = _real_env(tools, extra={"FLUXCV_DATABASE_URL": source_url})

    result = _run_script(BACKUP_DB_SCRIPT, [backup_dir.as_posix()], env)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    _assert_no_leak(result.stdout, secret)
    dumps = list(backup_dir.glob("*.dump"))
    assert len(dumps) == 1
    dump_path = dumps[0]
    assert re.fullmatch(r"fluxcv-db-\d{8}T\d{6}Z\.dump", dump_path.name)
    assert dump_path.read_bytes().startswith(b"PGDMP")
    checksum_path = Path(str(dump_path) + ".sha256")
    assert checksum_path.read_text(encoding="utf-8") == (
        f"{_sha256_file(dump_path)}  {dump_path.name}\n"
    )
    assert dump_path.as_posix() in result.stdout.replace("\\", "/")
    assert checksum_path.as_posix() in result.stdout.replace("\\", "/")
    assert sorted(path.name for path in backup_dir.iterdir()) == sorted(
        [dump_path.name, checksum_path.name]
    )
    _assert_no_temp_files(backup_dir)

