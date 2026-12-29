"""Direct PostgreSQL queries for tests (never exposed as production APIs)."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, List, Optional

from app.db.connection import get_connection

BUSINESS_TABLES = (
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
)


def wallet_rows() -> List[dict]:
    with get_connection() as conn:
        return list(
            conn.execute(
                "SELECT * FROM credit_wallets ORDER BY user_id"
            ).fetchall()
        )


def credit_transaction_rows(user_id: Optional[str] = None) -> List[dict]:
    with get_connection() as conn:
        if user_id is None:
            return list(
                conn.execute(
                    "SELECT * FROM credit_transactions ORDER BY id"
                ).fetchall()
            )
        return list(
            conn.execute(
                "SELECT * FROM credit_transactions "
                "WHERE user_id = %s ORDER BY id",
                (user_id,),
            ).fetchall()
        )


def ensure_wallet(user_id: str, initial: Optional[int] = None) -> int:
    """Pre-open a wallet (and one signup row) before snapshotting digests."""
    if initial is None:
        from app.config import settings

        initial = int(settings.FLUXCV_SIGNUP_CREDITS)
    with get_connection() as conn:
        row = conn.execute(
            "INSERT INTO credit_wallets (user_id, balance) VALUES (%s, %s) "
            "ON CONFLICT (user_id) DO NOTHING RETURNING balance",
            (user_id, initial),
        ).fetchone()
        if row is not None and initial > 0:
            conn.execute(
                "INSERT INTO credit_transactions "
                "(user_id, action, delta, balance_after) "
                "VALUES (%s, 'signup', %s, %s)",
                (user_id, initial, initial),
            )
        if row is not None:
            return int(row["balance"])
        existing = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = %s",
            (user_id,),
        ).fetchone()
        return int(existing["balance"])


def usage_rows() -> List[dict]:
    with get_connection() as conn:
        return list(
            conn.execute("SELECT * FROM llm_usage_events ORDER BY id").fetchall()
        )


def account_rows() -> List[dict]:
    with get_connection() as conn:
        return list(
            conn.execute(
                "SELECT * FROM accounts ORDER BY username_lower"
            ).fetchall()
        )


def profile_documents() -> Dict[str, dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT user_id, profile FROM user_profiles ORDER BY user_id"
        ).fetchall()
    return {row["user_id"]: row["profile"] for row in rows}


def point_library_row(user_id: str) -> Optional[dict]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM point_libraries WHERE user_id = %s", (user_id,)
        ).fetchone()


def resume_row(user_id: str) -> Optional[dict]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM resume_snapshots WHERE user_id = %s", (user_id,)
        ).fetchone()


def backup_rows(user_id: str) -> List[dict]:
    with get_connection() as conn:
        return list(
            conn.execute(
                "SELECT * FROM point_library_backups "
                "WHERE user_id = %s ORDER BY id",
                (user_id,),
            ).fetchall()
        )


def table_counts() -> Dict[str, int]:
    counts: Dict[str, int] = {}
    with get_connection() as conn:
        for table in BUSINESS_TABLES:
            counts[table] = conn.execute(
                f"SELECT count(*) AS count FROM {table}"
            ).fetchone()["count"]
    return counts


def business_digest(exclude: Iterable[str] = ()) -> str:
    """Stable SHA-256 over business table rows (schema version excluded)."""
    excluded = set(exclude)
    snapshot: Dict[str, Any] = {}
    with get_connection() as conn:
        for table in BUSINESS_TABLES:
            if table in excluded:
                continue
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
            snapshot[table] = [
                {key: value for key, value in row.items()} for row in rows
            ]
    payload = json.dumps(
        snapshot, ensure_ascii=False, sort_keys=True, default=str
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
