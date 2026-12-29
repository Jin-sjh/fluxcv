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
from app.exceptions import (
    AccountNotFound,
    DemoAccountProtected,
    FluxCVException,
    UsernameTaken,
)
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

_INSERT_COLUMNS = (
    "username_lower, username, user_id, password_hash, password_version, "
    "active_sessions, is_demo, created_at"
)
_COLUMNS = (
    f"{_INSERT_COLUMNS}, status, disabled_at, disabled_reason"
)

_ACCOUNT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_GOVERNANCE_REASON_LENGTH = 200
EVENT_DEFAULT_LIMIT = 50
EVENT_MAX_LIMIT = 200
_DELETABLE_USER_TABLES = (
    "user_profiles",
    "point_libraries",
    "point_library_backups",
    "resume_snapshots",
    "credit_transactions",
    "credit_wallets",
)


def _iso_timestamp(value: Any) -> Any:
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _row_to_account(row: Dict[str, Any]) -> Dict[str, Any]:
    sessions = row.get("active_sessions")
    disabled_at = row.get("disabled_at")
    return {
        "username": row["username"],
        "username_lower": row["username_lower"],
        "user_id": row["user_id"],
        "password_hash": row["password_hash"],
        "password_version": int(row["password_version"]),
        "active_sessions": list(sessions) if isinstance(sessions, list) else [],
        "is_demo": bool(row["is_demo"]),
        "created_at": _iso_timestamp(row["created_at"]),
        "status": row.get("status") or "active",
        "disabled_at": (
            _iso_timestamp(disabled_at) if disabled_at is not None else None
        ),
        "disabled_reason": row.get("disabled_reason"),
    }


def _account_view(account: Dict[str, Any]) -> Dict[str, Any]:
    """Public account metadata for admin governance (credential-free)."""
    return {
        "user_id": account["user_id"],
        "username": account["username"],
        "status": account["status"],
        "is_demo": account["is_demo"],
        "created_at": account["created_at"],
        "disabled_at": account["disabled_at"],
        "disabled_reason": account["disabled_reason"],
        "active_session_count": len(account["active_sessions"]),
    }


def _event_view(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": int(row["id"]),
        "user_id": row["user_id"],
        "username": row["username"],
        "action": row["action"],
        "reason": row["reason"],
        "created_at": _iso_timestamp(row["created_at"]),
    }


def _validate_governance_user_id(user_id: Any) -> str:
    if not isinstance(user_id, str) or not _ACCOUNT_ID_PATTERN.fullmatch(user_id):
        raise FluxCVException(
            message=(
                "user_id must be 1-64 characters using only letters, "
                "digits, underscore and hyphen"
            ),
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "user_id"},
        )
    return user_id


def _normalize_governance_reason(reason: Any) -> Optional[str]:
    if reason is None:
        return None
    if not isinstance(reason, str):
        raise FluxCVException(
            message="Reason must be a string",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "reason"},
        )
    normalized = reason.strip()
    if len(normalized) > MAX_GOVERNANCE_REASON_LENGTH:
        raise FluxCVException(
            message="Reason must not exceed 200 characters",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "reason"},
        )
    return normalized or None


def _validate_event_limit(limit: Any) -> int:
    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= EVENT_MAX_LIMIT
    ):
        raise FluxCVException(
            message="limit must be an integer between 1 and 200",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "limit"},
        )
    return limit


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
            INSERT INTO accounts ({_INSERT_COLUMNS})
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


def list_accounts() -> list[Dict[str, Any]]:
    """Return every account's public governance view, newest first."""
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT {_COLUMNS}
            FROM accounts
            ORDER BY created_at DESC, user_id ASC
            """
        ).fetchall()
    return [_account_view(_row_to_account(row)) for row in rows]


def list_account_events(limit: int = EVENT_DEFAULT_LIMIT) -> list[Dict[str, Any]]:
    """Return recent governance events, newest first."""
    limit = _validate_event_limit(limit)
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, user_id, username, action, reason, created_at
            FROM account_events
            ORDER BY created_at DESC, id DESC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
    return [_event_view(row) for row in rows]


def _lock_account(
    connection: Any, user_id: str
) -> Dict[str, Any]:
    row = connection.execute(
        f"SELECT {_COLUMNS} FROM accounts WHERE user_id = %s FOR UPDATE",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AccountNotFound(user_id)
    return _row_to_account(row)


def _insert_account_event(
    connection: Any,
    *,
    user_id: str,
    username: str,
    action: str,
    reason: Optional[str],
) -> None:
    connection.execute(
        """
        INSERT INTO account_events (user_id, username, action, reason)
        VALUES (%s, %s, %s, %s)
        """,
        (user_id, username, action, reason),
    )


def _delete_rows_for_table(
    connection: Any, table: str, user_id: str
) -> None:
    connection.execute(
        f"DELETE FROM {table} WHERE user_id = %s",
        (user_id,),
    )


def _action_result(
    *, changed: bool, account: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    return {
        "success": True,
        "changed": changed,
        "account": _account_view(account) if account is not None else None,
    }


def disable_account(
    user_id: str, reason: Optional[str] = None
) -> Dict[str, Any]:
    """Disable an account, revoke all sessions and record a governance event."""
    user_id = _validate_governance_user_id(user_id)
    reason = _normalize_governance_reason(reason)
    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["status"] == "disabled":
            return _action_result(changed=False, account=account)
        updated_row = connection.execute(
            f"""
            UPDATE accounts
            SET status = 'disabled',
                disabled_at = now(),
                disabled_reason = %s,
                password_version = password_version + 1,
                active_sessions = '[]'::jsonb
            WHERE user_id = %s
            RETURNING {_COLUMNS}
            """,
            (reason, user_id),
        ).fetchone()
        updated = _row_to_account(updated_row)
        _insert_account_event(
            connection,
            user_id=updated["user_id"],
            username=updated["username"],
            action="disable",
            reason=reason,
        )
    return _action_result(changed=True, account=updated)


def enable_account(
    user_id: str, reason: Optional[str] = None
) -> Dict[str, Any]:
    """Re-enable a disabled account without restoring old sessions."""
    user_id = _validate_governance_user_id(user_id)
    reason = _normalize_governance_reason(reason)
    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["status"] == "active":
            return _action_result(changed=False, account=account)
        updated_row = connection.execute(
            f"""
            UPDATE accounts
            SET status = 'active',
                disabled_at = NULL,
                disabled_reason = NULL
            WHERE user_id = %s
            RETURNING {_COLUMNS}
            """,
            (user_id,),
        ).fetchone()
        updated = _row_to_account(updated_row)
        _insert_account_event(
            connection,
            user_id=updated["user_id"],
            username=updated["username"],
            action="enable",
            reason=reason,
        )
    return _action_result(changed=True, account=updated)


def revoke_account_sessions(
    user_id: str, reason: Optional[str] = None
) -> Dict[str, Any]:
    """Revoke every active session while keeping the password and status."""
    user_id = _validate_governance_user_id(user_id)
    reason = _normalize_governance_reason(reason)
    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if not account["active_sessions"]:
            return _action_result(changed=False, account=account)
        updated_row = connection.execute(
            f"""
            UPDATE accounts
            SET password_version = password_version + 1,
                active_sessions = '[]'::jsonb
            WHERE user_id = %s
            RETURNING {_COLUMNS}
            """,
            (user_id,),
        ).fetchone()
        updated = _row_to_account(updated_row)
        _insert_account_event(
            connection,
            user_id=updated["user_id"],
            username=updated["username"],
            action="revoke_sessions",
            reason=reason,
        )
    return _action_result(changed=True, account=updated)


def delete_account(
    user_id: str, reason: Optional[str] = None
) -> Dict[str, Any]:
    """Delete an account and its business rows in one transaction; events remain."""
    user_id = _validate_governance_user_id(user_id)
    reason = _normalize_governance_reason(reason)
    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["is_demo"]:
            raise DemoAccountProtected(user_id)
        for table in _DELETABLE_USER_TABLES:
            _delete_rows_for_table(connection, table, user_id)
        connection.execute(
            "DELETE FROM accounts WHERE user_id = %s",
            (user_id,),
        )
        _insert_account_event(
            connection,
            user_id=account["user_id"],
            username=account["username"],
            action="delete",
            reason=reason,
        )
    return _action_result(changed=True, account=None)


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
                INSERT INTO accounts ({_INSERT_COLUMNS})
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
