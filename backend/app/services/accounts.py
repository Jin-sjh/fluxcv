"""
Account storage and credential service.

Accounts live in the PostgreSQL ``accounts`` table keyed by ``username_lower``
with a unique immutable ``user_id``. Every record keeps the original-case
username plus the ``user_id`` that owns all business data. Passwords are
stored as bcrypt hashes only — never plaintext.

Change: user-auth (design Decisions 3, 5, 6); postgres-storage (Decision 4).
"""

import re
import secrets
import string
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import bcrypt

from app.config import settings
from app.db.connection import get_connection, unique_violation_constraint
from app.exceptions import FluxCVException, UsernameTaken
from app.utils import get_logger

logger = get_logger(__name__)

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

_COLUMNS = (
    "username_lower, username, user_id, password_hash, password_version, "
    "active_sessions, is_demo, created_at"
)


def _iso_timestamp(value: Any) -> Any:
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _row_to_account(row: Dict[str, Any]) -> Dict[str, Any]:
    sessions = row.get("active_sessions")
    return {
        "username": row["username"],
        "username_lower": row["username_lower"],
        "user_id": row["user_id"],
        "password_hash": row["password_hash"],
        "password_version": int(row["password_version"]),
        "active_sessions": list(sessions) if isinstance(sessions, list) else [],
        "is_demo": bool(row["is_demo"]),
        "created_at": _iso_timestamp(row["created_at"]),
    }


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


def _insert_account(
    *,
    username: str,
    username_lower: str,
    user_id: str,
    password_hash: str,
    is_demo: bool,
) -> Dict[str, Any]:
    with get_connection() as connection:
        row = connection.execute(
            f"""
            INSERT INTO accounts ({_COLUMNS})
            VALUES (%s, %s, %s, %s, %s, '[]'::jsonb, %s, now())
            RETURNING {_COLUMNS}
            """,
            (
                username_lower,
                username,
                user_id,
                password_hash,
                _INITIAL_PASSWORD_VERSION,
                is_demo,
            ),
        ).fetchone()
    return _row_to_account(row)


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
    password_hash = bcrypt.hashpw(
        password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    auto_id = user_id is None
    assigned_user_id = user_id if user_id is not None else _generate_user_id()
    attempts = 2 if auto_id else 1

    for attempt in range(attempts):
        try:
            return _insert_account(
                username=username,
                username_lower=username_lower,
                user_id=assigned_user_id,
                password_hash=password_hash,
                is_demo=is_demo,
            )
        except Exception as exc:
            constraint = unique_violation_constraint(exc)
            if constraint in {"accounts_pkey", "username_lower"}:
                raise UsernameTaken(details={"username": username}) from exc
            if constraint == "accounts_user_id_key":
                if attempt + 1 < attempts:
                    assigned_user_id = _generate_user_id()
                    continue
                raise RuntimeError("Could not allocate a unique user id") from exc
            raise
    raise AssertionError("unreachable")


def find_account_by_username(username: str) -> Optional[Dict[str, Any]]:
    """Case-folded lookup by username; None when absent."""
    if not isinstance(username, str):
        return None
    with get_connection() as connection:
        row = connection.execute(
            f"SELECT {_COLUMNS} FROM accounts WHERE username_lower = %s",
            (username.lower(),),
        ).fetchone()
    return _row_to_account(row) if row is not None else None


def find_account_by_user_id(user_id: str) -> Optional[Dict[str, Any]]:
    if not isinstance(user_id, str):
        return None
    with get_connection() as connection:
        row = connection.execute(
            f"SELECT {_COLUMNS} FROM accounts WHERE user_id = %s",
            (user_id,),
        ).fetchone()
    return _row_to_account(row) if row is not None else None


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
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE accounts
            SET active_sessions = active_sessions || jsonb_build_array(%s::text)
            WHERE username_lower = %s
              AND NOT (active_sessions @> jsonb_build_array(%s::text))
            """,
            (session_id, username_lower, session_id),
        )


def remove_session(username_lower: str, session_id: str) -> None:
    """Drop a session id from the account's active sessions (logout)."""
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE accounts
            SET active_sessions = active_sessions - %s::text
            WHERE username_lower = %s
              AND active_sessions @> jsonb_build_array(%s::text)
            """,
            (session_id, username_lower, session_id),
        )


def set_password(username_lower: str, new_password: str) -> Optional[Dict[str, Any]]:
    """Change password: new hash, password_version + 1, every session revoked."""
    validate_password(new_password)
    password_hash = bcrypt.hashpw(
        new_password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    with get_connection() as connection:
        row = connection.execute(
            f"""
            UPDATE accounts
            SET password_hash = %s,
                password_version = password_version + 1,
                active_sessions = '[]'::jsonb
            WHERE username_lower = %s
            RETURNING {_COLUMNS}
            """,
            (password_hash, username_lower),
        ).fetchone()
    return _row_to_account(row) if row is not None else None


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

    with get_connection() as connection:
        row = connection.execute(
            f"SELECT {_COLUMNS} FROM accounts WHERE username_lower = %s FOR UPDATE",
            (DEMO_USERNAME,),
        ).fetchone()
        if row is None:
            password_hash = bcrypt.hashpw(
                password.encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")
            inserted = connection.execute(
                f"""
                INSERT INTO accounts ({_COLUMNS})
                VALUES (%s, %s, %s, %s, %s, '[]'::jsonb, true, now())
                ON CONFLICT DO NOTHING
                RETURNING username_lower
                """,
                (
                    DEMO_USERNAME,
                    DEMO_USERNAME,
                    DEMO_USER_ID,
                    password_hash,
                    _INITIAL_PASSWORD_VERSION,
                ),
            ).fetchone()
            if inserted is not None:
                return
            # Another startup inserted the demo row concurrently: lock and sync it.
            row = connection.execute(
                f"SELECT {_COLUMNS} FROM accounts WHERE username_lower = %s FOR UPDATE",
                (DEMO_USERNAME,),
            ).fetchone()
            if row is None:
                return

        account = _row_to_account(row)
        if not account["is_demo"]:
            connection.execute(
                "UPDATE accounts SET is_demo = true WHERE username_lower = %s",
                (DEMO_USERNAME,),
            )
        if not verify_password(account, password):
            password_hash = bcrypt.hashpw(
                password.encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")
            connection.execute(
                "UPDATE accounts SET password_hash = %s WHERE username_lower = %s",
                (password_hash, DEMO_USERNAME),
            )
