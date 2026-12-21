"""
Account storage and credential service.

Accounts live in ``DATA_DIR/accounts.json``, a single JSON object keyed by
``username_lower`` (the unique key). Every record keeps the original-case
username plus an immutable ``user_id`` that owns all business data. Passwords
are stored as bcrypt hashes only — never plaintext.

Change: user-auth (design Decisions 3, 5, 6).
"""

import json
import os
import re
import secrets
import string
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import bcrypt

from app.config import settings
from app.exceptions import FluxCVException, UsernameTaken
from app.utils import get_logger

logger = get_logger(__name__)

ACCOUNTS_FILENAME = "accounts.json"

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 32
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")

PASSWORD_MIN_LENGTH = 8
# bcrypt only reads the first 72 bytes of its input; longer passwords are
# refused so a silently truncated password can never come back to bite.
PASSWORD_MAX_BYTES = 72

_INITIAL_PASSWORD_VERSION = 1

_USER_ID_ALPHABET = string.ascii_lowercase + string.digits

DEMO_USERNAME = "demo"
DEMO_USER_ID = "user_demo_showcase"


def _accounts_path():
    return settings.DATA_DIR / ACCOUNTS_FILENAME


def _load_accounts() -> Dict[str, Dict[str, Any]]:
    """Read accounts.json; a missing (or unreadable) file means no accounts."""
    path = _accounts_path()
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        logger.error(f"Failed to read {ACCOUNTS_FILENAME}: {exc}")
        return {}
    return data if isinstance(data, dict) else {}


def _save_accounts(accounts_store: Dict[str, Dict[str, Any]]) -> None:
    """Atomic write: temp file in the same directory, then os.replace."""
    path = _accounts_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(accounts_store, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def _generate_user_id() -> str:
    """Mirror the frontend format: user_<epoch_ms>_<6 base36 chars>."""
    rand = "".join(secrets.choice(_USER_ID_ALPHABET) for _ in range(6))
    return f"user_{int(time.time() * 1000)}_{rand}"


def validate_username(username: str) -> None:
    if (
        not isinstance(username, str)
        or not USERNAME_MIN_LENGTH <= len(username) <= USERNAME_MAX_LENGTH
        or not USERNAME_PATTERN.fullmatch(username)
    ):
        raise FluxCVException(
            message="Username must be 3-32 characters using only letters, digits and underscore",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "username"},
        )


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < PASSWORD_MIN_LENGTH:
        raise FluxCVException(
            message="Password must be at least 8 characters",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "password"},
        )
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise FluxCVException(
            message="Password must not exceed 72 bytes",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "password"},
        )


def create_account(
    username: str,
    password: str,
    *,
    user_id: Optional[str] = None,
    is_demo: bool = False,
) -> Dict[str, Any]:
    """Create an account; raises UsernameTaken on case-folded duplicates."""
    validate_username(username)
    validate_password(password)

    username_lower = username.lower()
    accounts_store = _load_accounts()
    if username_lower in accounts_store:
        raise UsernameTaken(details={"username": username})

    record = {
        "username": username,
        "username_lower": username_lower,
        "user_id": user_id or _generate_user_id(),
        "password_hash": bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8"),
        "password_version": _INITIAL_PASSWORD_VERSION,
        "active_sessions": [],
        "is_demo": is_demo,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    accounts_store[username_lower] = record
    _save_accounts(accounts_store)
    return dict(record)


def find_account_by_username(username: str) -> Optional[Dict[str, Any]]:
    """Case-folded lookup by username; None when absent."""
    if not isinstance(username, str):
        return None
    record = _load_accounts().get(username.lower())
    return dict(record) if record else None


def find_account_by_user_id(user_id: str) -> Optional[Dict[str, Any]]:
    for record in _load_accounts().values():
        if record.get("user_id") == user_id:
            return dict(record)
    return None


def verify_password(account: Optional[Dict[str, Any]], password: str) -> bool:
    if not account or not isinstance(password, str):
        return False
    try:
        return bcrypt.checkpw(
            password.encode("utf-8"), account["password_hash"].encode("utf-8")
        )
    except (ValueError, KeyError):
        return False


def record_session(username_lower: str, session_id: str) -> None:
    """Append a session id to the account's active sessions (no-op if absent)."""
    accounts_store = _load_accounts()
    record = accounts_store.get(username_lower)
    if record is None:
        return
    if session_id not in record["active_sessions"]:
        record["active_sessions"].append(session_id)
        _save_accounts(accounts_store)


def remove_session(username_lower: str, session_id: str) -> None:
    """Drop a session id from the account's active sessions (logout)."""
    accounts_store = _load_accounts()
    record = accounts_store.get(username_lower)
    if record is None:
        return
    if session_id in record["active_sessions"]:
        record["active_sessions"].remove(session_id)
        _save_accounts(accounts_store)


def set_password(username_lower: str, new_password: str) -> Optional[Dict[str, Any]]:
    """Change password: new hash, password_version + 1, every session revoked."""
    validate_password(new_password)
    accounts_store = _load_accounts()
    record = accounts_store.get(username_lower)
    if record is None:
        return None
    record["password_hash"] = bcrypt.hashpw(
        new_password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    record["password_version"] = (
        int(record.get("password_version", _INITIAL_PASSWORD_VERSION)) + 1
    )
    record["active_sessions"] = []
    _save_accounts(accounts_store)
    return dict(record)


def ensure_demo_account() -> None:
    """Ensure the preset demo account (Decision 8), idempotent across startups.

    Runs at startup only when ``FLUXCV_DEMO_ACCOUNT_ENABLED`` is true and the
    password is non-blank; a blank password means "not enabled" plus a warning.
    Existing records keep their ``user_id``, ``password_version`` and
    ``active_sessions`` — only the hash (when it no longer matches the
    configured password) and ``is_demo`` are synced.
    """
    if not settings.FLUXCV_DEMO_ACCOUNT_ENABLED:
        return
    password = (settings.FLUXCV_DEMO_ACCOUNT_PASSWORD or "").strip()
    if not password:
        logger.warning(
            "FLUXCV_DEMO_ACCOUNT_ENABLED is true but FLUXCV_DEMO_ACCOUNT_PASSWORD "
            "is blank: demo account stays disabled"
        )
        return
    if find_account_by_username(DEMO_USERNAME) is None:
        create_account(DEMO_USERNAME, password, user_id=DEMO_USER_ID, is_demo=True)
        return
    accounts_store = _load_accounts()
    record = accounts_store[DEMO_USERNAME]
    record["is_demo"] = True
    if not verify_password(record, password):
        record["password_hash"] = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
    _save_accounts(accounts_store)
