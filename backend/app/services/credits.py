"""Credit wallet, admission and ledger service (change credits-billing).

Wallets live in ``credit_wallets`` (one integer balance per user_id); every
balance change writes one row to ``credit_transactions``. Normal accounts get
their initial ``FLUXCV_SIGNUP_CREDITS`` once, lazily, the first time credit
data is needed. The preset demo account is exempt and never gets a wallet.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.config import settings
from app.db.connection import get_connection
from app.exceptions import (
    AccountNotFound,
    FluxCVException,
    InsufficientCredits,
)

USER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

ADJUST_MAX_DELTA = 1_000_000
ADJUST_REASON_MAX_LENGTH = 200
TRANSACTION_DEFAULT_LIMIT = 50
TRANSACTION_MAX_LIMIT = 200


def _validation_error(field: str, message: str) -> FluxCVException:
    return FluxCVException(
        message=message,
        code="VALIDATION_ERROR",
        status_code=422,
        details={"field": field},
    )


def _iso_timestamp(value: Any) -> Any:
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def validate_user_id(user_id: Any) -> str:
    """Accept only the same account id format used by account governance."""
    if not isinstance(user_id, str) or not USER_ID_PATTERN.fullmatch(user_id):
        raise _validation_error(
            "user_id",
            "user_id must be 1-64 characters using only letters, digits, "
            "underscore and hyphen",
        )
    return user_id


def _lock_account(connection: Any, user_id: str) -> Dict[str, Any]:
    """Lock the account row first (account -> wallet lock order)."""
    row = connection.execute(
        "SELECT user_id, username, is_demo FROM accounts "
        "WHERE user_id = %s FOR UPDATE",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AccountNotFound(user_id)
    return row


def _ensure_wallet(connection: Any, user_id: str) -> int:
    """Open the normal account's wallet once and return its balance.

    Callers must already hold the account row lock and must not call this for
    a demo account.
    """
    initial = int(settings.FLUXCV_SIGNUP_CREDITS)
    inserted = connection.execute(
        """
        INSERT INTO credit_wallets (user_id, balance)
        VALUES (%s, %s)
        ON CONFLICT (user_id) DO NOTHING
        RETURNING balance
        """,
        (user_id, initial),
    ).fetchone()
    if inserted is not None:
        if initial > 0:
            connection.execute(
                """
                INSERT INTO credit_transactions
                    (user_id, action, delta, balance_after)
                VALUES (%s, 'signup', %s, %s)
                """,
                (user_id, initial, initial),
            )
        return int(inserted["balance"])
    existing = connection.execute(
        "SELECT balance FROM credit_wallets WHERE user_id = %s FOR UPDATE",
        (user_id,),
    ).fetchone()
    if existing is None:
        raise RuntimeError("credit wallet disappeared while holding account lock")
    return int(existing["balance"])


def get_balance(user_id: str) -> Dict[str, Any]:
    """Session-facing balance view; opens a normal account's wallet on first need."""
    user_id = validate_user_id(user_id)
    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["is_demo"]:
            return {"balance": None, "exempt": True}
        balance = _ensure_wallet(connection, user_id)
        return {"balance": balance, "exempt": False}


def ensure_can_call(user_id: str) -> None:
    """Admission check before upstream LLM calls.

    Opens/reads the wallet in its own committed transaction, then rejects
    normal accounts with balance < 1. Demo accounts pass without a wallet.
    """
    user_id = validate_user_id(user_id)
    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["is_demo"]:
            return None
        balance = _ensure_wallet(connection, user_id)
    if balance < 1:
        raise InsufficientCredits(balance)
    return None


def account_view(row: Dict[str, Any], balance: Optional[int]) -> Dict[str, Any]:
    """Whitelisted admin credit-account view (no credentials)."""
    is_demo = bool(row.get("is_demo"))
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "status": row.get("status") or "active",
        "is_demo": is_demo,
        "exempt": is_demo,
        "balance": None if is_demo else (
            int(balance) if balance is not None else None
        ),
        "created_at": _iso_timestamp(row["created_at"]),
    }


def transaction_view(row: Dict[str, Any]) -> Dict[str, Any]:
    """Whitelisted credit transaction view (no prompts, answers or secrets)."""
    total_tokens = row.get("total_tokens")
    usage_event_id = row.get("usage_event_id")
    return {
        "id": int(row["id"]),
        "user_id": row["user_id"],
        "action": row["action"],
        "delta": int(row["delta"]),
        "balance_after": int(row["balance_after"]),
        "reason": row.get("reason"),
        "purpose": row.get("purpose"),
        "model": row.get("model"),
        "total_tokens": None if total_tokens is None else int(total_tokens),
        "usage_event_id": (
            None if usage_event_id is None else int(usage_event_id)
        ),
        "created_at": _iso_timestamp(row["created_at"]),
    }
