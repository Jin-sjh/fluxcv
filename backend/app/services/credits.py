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

import app.database as database
from app.config import settings
from app.db.connection import get_connection
from app.exceptions import (
    AccountNotFound,
    DemoAccountProtected,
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


def calculate_cost(total_tokens: int) -> int:
    """Integer credits charged for a successful call: max(1, ceil(tokens/1000))."""
    total = int(total_tokens)
    return max(1, (total + 999) // 1000)


def _insert_usage_row(connection: Any, usage_row: Dict[str, Any]) -> int:
    return database.insert_llm_usage_row(connection, usage_row)


def _deduct_balance(connection: Any, user_id: str, cost: int) -> int:
    row = connection.execute(
        """
        UPDATE credit_wallets
        SET balance = balance - %s, updated_at = now()
        WHERE user_id = %s
        RETURNING balance
        """,
        (cost, user_id),
    ).fetchone()
    if row is None:
        raise RuntimeError("credit wallet missing during charge")
    return int(row["balance"])


def _insert_usage_transaction(
    connection: Any,
    *,
    user_id: str,
    cost: int,
    balance_after: int,
    purpose: str,
    model: str,
    total_tokens: int,
    usage_event_id: int,
) -> None:
    connection.execute(
        """
        INSERT INTO credit_transactions (
            user_id, action, delta, balance_after,
            purpose, model, total_tokens, usage_event_id
        ) VALUES (%s, 'usage', %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            -int(cost),
            int(balance_after),
            purpose,
            model,
            int(total_tokens),
            int(usage_event_id),
        ),
    )


def record_usage_and_charge(
    *,
    user_id: str,
    usage_row: Dict[str, Any],
) -> None:
    """Insert a successful usage row and charge normal accounts atomically.

    The usage row, wallet update and ``action=usage`` ledger row commit or
    roll back together. Demo accounts only record the usage row (exempt).
    """
    user_id = validate_user_id(user_id)
    purpose = usage_row["purpose"]
    model = usage_row["model"]
    total_tokens = int(usage_row.get("total_tokens") or 0)
    cost = calculate_cost(total_tokens)

    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["is_demo"]:
            _insert_usage_row(connection, usage_row)
            return None
        _ensure_wallet(connection, user_id)
        usage_event_id = _insert_usage_row(connection, usage_row)
        balance_after = _deduct_balance(connection, user_id, cost)
        _insert_usage_transaction(
            connection,
            user_id=user_id,
            cost=cost,
            balance_after=balance_after,
            purpose=purpose,
            model=model,
            total_tokens=total_tokens,
            usage_event_id=usage_event_id,
        )
    return None


def list_credit_accounts() -> Dict[str, Any]:
    """Admin credit list: lock accounts, open normal wallets, whitelist views."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT user_id, username, status, is_demo, created_at
            FROM accounts
            ORDER BY created_at DESC, user_id ASC
            FOR UPDATE
            """
        ).fetchall()
        views = []
        for row in rows:
            if row["is_demo"]:
                views.append(account_view(row, None))
            else:
                balance = _ensure_wallet(connection, row["user_id"])
                views.append(account_view(row, balance))
    return {"accounts": views, "total": len(views)}


def _validate_transaction_limit(limit: Any) -> int:
    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= TRANSACTION_MAX_LIMIT
    ):
        raise _validation_error("limit", "limit must be an integer between 1 and 200")
    return limit


def list_credit_transactions(
    user_id: Optional[str] = None,
    limit: int = TRANSACTION_DEFAULT_LIMIT,
) -> Dict[str, Any]:
    """Admin credit transaction query, newest first (time desc, id desc)."""
    if user_id is not None:
        user_id = validate_user_id(user_id)
    limit = _validate_transaction_limit(limit)
    sql = (
        "SELECT id, user_id, action, delta, balance_after, reason, purpose, "
        "model, total_tokens, usage_event_id, created_at "
        "FROM credit_transactions"
    )
    params: list[Any] = []
    if user_id is not None:
        sql += " WHERE user_id = %s"
        params.append(user_id)
    sql += " ORDER BY created_at DESC, id DESC LIMIT %s"
    params.append(limit)
    with get_connection() as connection:
        rows = connection.execute(sql, params).fetchall()
    views = [transaction_view(row) for row in rows]
    return {"transactions": views, "count": len(views)}


def _validate_adjust_delta(delta: Any) -> int:
    if (
        isinstance(delta, bool)
        or not isinstance(delta, int)
        or delta == 0
        or abs(delta) > ADJUST_MAX_DELTA
    ):
        raise _validation_error(
            "delta",
            "delta must be a non-zero integer with absolute value at most 1000000",
        )
    return delta


def _normalize_adjust_reason(reason: Any) -> str:
    if not isinstance(reason, str):
        raise _validation_error("reason", "reason must be a string")
    normalized = reason.strip()
    if not normalized or len(normalized) > ADJUST_REASON_MAX_LENGTH:
        raise _validation_error(
            "reason", "reason must be 1-200 characters after trimming"
        )
    return normalized


def adjust_user_credits(user_id: str, delta: int, reason: str) -> Dict[str, Any]:
    """Admin balance adjustment in one transaction with its admin_adjust row."""
    user_id = validate_user_id(user_id)
    delta = _validate_adjust_delta(delta)
    reason = _normalize_adjust_reason(reason)

    with get_connection() as connection:
        account = _lock_account(connection, user_id)
        if account["is_demo"]:
            raise DemoAccountProtected(
                user_id, message="演示账号不可调整积分"
            )
        current_balance = _ensure_wallet(connection, user_id)
        if delta < 0 and current_balance + delta < 0:
            raise _validation_error(
                "delta", "reduction must not make the balance negative"
            )
        updated = connection.execute(
            """
            UPDATE credit_wallets
            SET balance = balance + %s, updated_at = now()
            WHERE user_id = %s
            RETURNING balance
            """,
            (delta, user_id),
        ).fetchone()
        if updated is None:
            raise RuntimeError("credit wallet missing during adjustment")
        new_balance = int(updated["balance"])
        transaction_row = connection.execute(
            """
            INSERT INTO credit_transactions (
                user_id, action, delta, balance_after, reason
            ) VALUES (%s, 'admin_adjust', %s, %s, %s)
            RETURNING id, user_id, action, delta, balance_after, reason,
                      purpose, model, total_tokens, usage_event_id, created_at
            """,
            (user_id, delta, new_balance, reason),
        ).fetchone()
    return {
        "success": True,
        "balance": new_balance,
        "transaction": transaction_view(transaction_row),
    }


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
