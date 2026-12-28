"""Seed tracked demo data into PostgreSQL (explicit whitelist, idempotent)."""

from __future__ import annotations

import fnmatch
import json
import logging
import sys
from pathlib import Path
from typing import Dict, Optional

from app.config import settings
from app.db.connection import close_database, get_connection, jsonb
from app.db.documents import legacy_profile_document
from app.db.ids import validate_user_id

logger = logging.getLogger(__name__)

# Whitelist: demo profile files only (patterns use fnmatch semantics).
DEMO_PROFILE_FILES = (
    "user_demo_*.json",
    "user_fullstack_001.json",
    "user_foauujth.json",
)
CHAT_SESSIONS_FILE = "chat_sessions.json"


def _profile_files(source_dir: Path):
    for pattern in DEMO_PROFILE_FILES:
        if any(ch in pattern for ch in "*?["):
            for path in sorted(source_dir.glob(pattern)):
                if path.is_file():
                    yield path
        else:
            path = source_dir / pattern
            if path.is_file():
                yield path
            elif source_dir.is_dir():
                logger.warning("Seed profile file missing: %s", pattern)


def _resolve_user_id(payload: dict, path: Path):
    top = payload.get("user_id")
    if top not in (None, ""):
        return top
    profile = payload.get("user_profile")
    if isinstance(profile, dict):
        nested = profile.get("user_id")
        if nested not in (None, ""):
            return nested
    stem = path.stem
    if stem.startswith("user_"):
        return stem
    return None


def _read_json_file(path: Path, label: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning("Skipping %s %s: %s", label, path.name, type(exc).__name__)
        return None


def seed_demo_data(source_dir: Optional[Path] = None) -> Dict[str, int]:
    """Insert whitelisted demo profiles and chat sessions without overwriting.

    Returns ``profiles_inserted``, ``profiles_skipped`` and
    ``chat_sessions_inserted``. Raises ``RuntimeError("data directory not found")``
    when the source directory is missing.
    """
    directory = Path(source_dir) if source_dir is not None else Path(settings.DATA_DIR)
    if not directory.exists() or not directory.is_dir():
        raise RuntimeError("data directory not found")

    profiles_inserted = 0
    profiles_skipped = 0
    chat_sessions_inserted = 0

    with get_connection() as conn:
        # Touch the database even for an empty source directory so missing URL
        # or unreachable database fails fast in the CLI.
        conn.execute("SELECT 1")

        seen_files = set()
        for path in _profile_files(directory):
            if path.name in seen_files:
                continue
            seen_files.add(path.name)
            payload = _read_json_file(path, "seed file")
            if payload is None:
                profiles_skipped += 1
                continue
            if not isinstance(payload, dict):
                logger.warning("Skipping seed file %s: expected JSON object", path.name)
                profiles_skipped += 1
                continue
            user_id = _resolve_user_id(payload, path)
            try:
                validate_user_id(user_id)
            except Exception:
                logger.warning("Skipping seed file %s: invalid user_id", path.name)
                profiles_skipped += 1
                continue
            document = legacy_profile_document(user_id, payload)
            inserted = conn.execute(
                "INSERT INTO user_profiles (user_id, profile) VALUES (%s, %s) "
                "ON CONFLICT (user_id) DO NOTHING RETURNING user_id",
                (user_id, jsonb(document)),
            ).fetchone()
            if inserted:
                profiles_inserted += 1
            else:
                profiles_skipped += 1

        chat_path = directory / CHAT_SESSIONS_FILE
        if chat_path.is_file():
            chat_sessions = _read_json_file(chat_path, "seed file")
            if chat_sessions is not None:
                if isinstance(chat_sessions, dict):
                    for session_id in sorted(chat_sessions):
                        inserted = conn.execute(
                            "INSERT INTO chat_sessions (session_id, data) "
                            "VALUES (%s, %s) ON CONFLICT (session_id) DO NOTHING "
                            "RETURNING session_id",
                            (session_id, jsonb(chat_sessions[session_id])),
                        ).fetchone()
                        if inserted:
                            chat_sessions_inserted += 1
                else:
                    logger.warning(
                        "Skipping seed file %s: expected JSON object", chat_path.name
                    )
        else:
            logger.warning("Seed session file missing: %s", CHAT_SESSIONS_FILE)

    return {
        "profiles_inserted": profiles_inserted,
        "profiles_skipped": profiles_skipped,
        "chat_sessions_inserted": chat_sessions_inserted,
    }


def _error_reason(exc: Exception) -> str:
    message = str(exc)
    if message.startswith("FLUXCV_DATABASE_URL is not set"):
        return "FLUXCV_DATABASE_URL is not set"
    if message.startswith("PostgreSQL is not reachable"):
        return "PostgreSQL is not reachable"
    if message == "data directory not found":
        return "data directory not found"
    return "database error"


def main() -> int:
    try:
        result = seed_demo_data()
    except Exception as exc:
        print(f"seed failed: {_error_reason(exc)}", file=sys.stderr)
        return 1
    finally:
        close_database()
    print(
        "profiles inserted={profiles_inserted} skipped={profiles_skipped} "
        "chat_sessions inserted={chat_sessions_inserted}".format(**result)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
