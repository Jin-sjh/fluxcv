"""Credit service wallet, balance admission and view tests (change credits-billing)."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from pydantic import ValidationError

from app import database
from app.config import settings
from app.db.connection import get_connection
from app.exceptions import (
    AccountNotFound,
    DemoAccountProtected,
    FluxCVException,
    InsufficientCredits,
)
from app.models.credits import AdminCreditAdjustRequest
from app.services import accounts, credits
import db_helpers

PASSWORD = "super-secret-1"


def _create_account(username="alice", **kwargs):
    return accounts.create_account(username, PASSWORD, **kwargs)


def _create_demo():
    return accounts.create_account(
        "demo",
        PASSWORD,
        user_id=accounts.DEMO_USER_ID,
        is_demo=True,
    )


def _insert_wallet(user_id, balance, created_at=None, updated_at=None):
    with get_connection() as conn:
        if created_at is None:
            conn.execute(
                "INSERT INTO credit_wallets (user_id, balance) VALUES (%s, %s) "
                "ON CONFLICT (user_id) DO UPDATE SET balance = EXCLUDED.balance",
                (user_id, balance),
            )
        else:
            conn.execute(
                "INSERT INTO credit_wallets "
                "(user_id, balance, created_at, updated_at) "
                "VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (user_id) DO UPDATE SET balance = EXCLUDED.balance",
                (user_id, balance, created_at, updated_at or created_at),
            )


def test_insufficient_credits_exception_contract():
    exc = InsufficientCredits(balance=-2)
    assert isinstance(exc, FluxCVException)
    assert exc.status_code == 402
    assert exc.code == "INSUFFICIENT_CREDITS"
    assert exc.message == "积分不足，请联系管理员调整后再试"
    assert exc.details == {"balance": -2, "required": 1}
    assert exc.log_level == "warning"
    assert InsufficientCredits(balance=0).to_dict() == {
        "status": "error",
        "code": "INSUFFICIENT_CREDITS",
        "message": "积分不足，请联系管理员调整后再试",
        "details": {"balance": 0, "required": 1},
    }


def test_demo_account_protected_supports_custom_message_without_changing_default():
    default = DemoAccountProtected("user_demo_showcase")
    assert default.status_code == 409
    assert default.code == "DEMO_ACCOUNT_PROTECTED"
    assert default.message == "演示账号不可删除"
    assert default.details == {"user_id": "user_demo_showcase"}

    custom = DemoAccountProtected(
        "user_demo_showcase", message="演示账号不可调整积分"
    )
    assert custom.status_code == 409
    assert custom.code == "DEMO_ACCOUNT_PROTECTED"
    assert custom.message == "演示账号不可调整积分"
    assert custom.details == {"user_id": "user_demo_showcase"}


def test_admin_credit_adjust_request_is_strict_and_forbids_extra_fields():
    model = AdminCreditAdjustRequest(user_id="user_1", delta=-5, reason="manual")
    assert model.user_id == "user_1"
    assert model.delta == -5
    assert model.reason == "manual"

    for payload in (
        {"user_id": "user_1", "delta": True, "reason": "manual"},
        {"user_id": "user_1", "delta": 1.5, "reason": "manual"},
        {"user_id": "user_1", "delta": "5", "reason": "manual"},
        {"user_id": "user_1", "delta": 0.0, "reason": "manual"},
        {"user_id": "user_1", "delta": 5, "reason": "manual", "extra": 1},
    ):
        with pytest.raises(ValidationError):
            AdminCreditAdjustRequest(**payload)


@pytest.mark.parametrize("bad_id", ["", "bad id", "a/b", "a" * 65, None, 123])
def test_validate_user_id_rejects_invalid_formats(bad_id):
    for call in (
        lambda: credits.get_balance(bad_id),
        lambda: credits.ensure_can_call(bad_id),
    ):
        with pytest.raises(FluxCVException) as info:
            call()
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "user_id"}


def test_first_balance_read_issues_default_signup_once():
    user = _create_account()
    uid = user["user_id"]

    assert credits.get_balance(uid) == {"balance": 100, "exempt": False}
    wallets = db_helpers.wallet_rows()
    assert len(wallets) == 1
    assert wallets[0]["user_id"] == uid
    assert wallets[0]["balance"] == 100
    transactions = db_helpers.credit_transaction_rows(uid)
    assert len(transactions) == 1
    signup = transactions[0]
    assert signup["action"] == "signup"
    assert signup["delta"] == 100
    assert signup["balance_after"] == 100
    assert signup["reason"] is None
    assert signup["purpose"] is None
    assert signup["model"] is None
    assert signup["total_tokens"] is None
    assert signup["usage_event_id"] is None

    assert credits.get_balance(uid) == {"balance": 100, "exempt": False}
    assert len(db_helpers.wallet_rows()) == 1
    assert len(db_helpers.credit_transaction_rows(uid)) == 1


def test_zero_signup_credits_creates_zero_wallet_without_signup_row():
    settings.FLUXCV_SIGNUP_CREDITS = 0
    user = _create_account()
    uid = user["user_id"]

    assert credits.get_balance(uid) == {"balance": 0, "exempt": False}
    assert [(row["user_id"], row["balance"]) for row in db_helpers.wallet_rows()] == [
        (uid, 0)
    ]
    assert db_helpers.credit_transaction_rows(uid) == []

    with pytest.raises(InsufficientCredits) as info:
        credits.ensure_can_call(uid)
    assert info.value.details == {"balance": 0, "required": 1}
    assert db_helpers.credit_transaction_rows(uid) == []


def test_existing_wallet_keeps_balance_when_config_changes():
    user = _create_account()
    uid = user["user_id"]
    assert credits.get_balance(uid)["balance"] == 100

    settings.FLUXCV_SIGNUP_CREDITS = 500
    assert credits.get_balance(uid) == {"balance": 100, "exempt": False}
    credits.ensure_can_call(uid)
    assert len(db_helpers.wallet_rows()) == 1
    assert db_helpers.wallet_rows()[0]["balance"] == 100
    transactions = db_helpers.credit_transaction_rows(uid)
    assert len(transactions) == 1
    assert transactions[0]["action"] == "signup"
    assert transactions[0]["delta"] == 100


def test_ensure_can_call_issues_initial_credits_then_checks_balance():
    user = _create_account()
    uid = user["user_id"]

    assert credits.ensure_can_call(uid) is None
    assert [row["balance"] for row in db_helpers.wallet_rows()] == [100]
    assert [row["action"] for row in db_helpers.credit_transaction_rows(uid)] == [
        "signup"
    ]

    _insert_wallet(uid, 0)
    with pytest.raises(InsufficientCredits) as zero:
        credits.ensure_can_call(uid)
    assert zero.value.details == {"balance": 0, "required": 1}

    _insert_wallet(uid, -3)
    with pytest.raises(InsufficientCredits) as negative:
        credits.ensure_can_call(uid)
    assert negative.value.details == {"balance": -3, "required": 1}

    _insert_wallet(uid, 1)
    assert credits.ensure_can_call(uid) is None
    assert len(db_helpers.credit_transaction_rows(uid)) == 1


def test_demo_account_never_gets_wallet_and_is_exempt():
    demo = _create_demo()
    uid = demo["user_id"]

    assert credits.get_balance(uid) == {"balance": None, "exempt": True}
    assert credits.ensure_can_call(uid) is None
    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []

    # Even a stray wallet row is neither read nor changed for a demo account.
    _insert_wallet(uid, 42)
    assert credits.get_balance(uid) == {"balance": None, "exempt": True}
    assert credits.ensure_can_call(uid) is None
    assert db_helpers.wallet_rows()[0]["balance"] == 42
    assert db_helpers.credit_transaction_rows() == []


def test_unknown_account_raises_account_not_found():
    for call in (
        lambda: credits.get_balance("user_missing"),
        lambda: credits.ensure_can_call("user_missing"),
    ):
        with pytest.raises(AccountNotFound) as info:
            call()
        assert info.value.status_code == 404
        assert info.value.code == "ACCOUNT_NOT_FOUND"
        assert info.value.details == {"user_id": "user_missing"}
    assert db_helpers.wallet_rows() == []


def test_concurrent_first_access_issues_wallet_and_signup_once():
    user = _create_account()
    uid = user["user_id"]
    workers = 6
    barrier = Barrier(workers)

    def read_balance(_):
        barrier.wait()
        return credits.get_balance(uid)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(read_balance, range(workers)))

    assert all(result == {"balance": 100, "exempt": False} for result in results)
    wallets = db_helpers.wallet_rows()
    assert len(wallets) == 1
    assert wallets[0]["balance"] == 100
    transactions = db_helpers.credit_transaction_rows(uid)
    assert len(transactions) == 1
    assert transactions[0]["action"] == "signup"
    assert transactions[0]["delta"] == 100
    assert transactions[0]["balance_after"] == 100


def test_account_view_whitelist_and_demo_projection():
    created = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    account_row = {
        "user_id": "user_alpha",
        "username": "Alice",
        "username_lower": "alice",
        "status": "active",
        "is_demo": False,
        "created_at": created.replace(tzinfo=None),
        "password_hash": "$2b$12$secret",
        "password_version": 9,
        "active_sessions": ["sid-secret"],
        "disabled_at": None,
        "disabled_reason": None,
    }
    view = credits.account_view(account_row, 70)
    assert set(view) == {
        "user_id",
        "username",
        "status",
        "is_demo",
        "exempt",
        "balance",
        "created_at",
    }
    assert view == {
        "user_id": "user_alpha",
        "username": "Alice",
        "status": "active",
        "is_demo": False,
        "exempt": False,
        "balance": 70,
        "created_at": "2026-01-02T03:04:05+00:00",
    }

    demo_view = credits.account_view(
        {
            **account_row,
            "user_id": "user_demo_showcase",
            "username": "demo",
            "is_demo": True,
        },
        None,
    )
    assert demo_view["is_demo"] is True
    assert demo_view["exempt"] is True
    assert demo_view["balance"] is None
    assert set(demo_view) == set(view)


def test_transaction_view_whitelist_and_timestamp_conversion():
    created = datetime(2026, 2, 3, 4, 5, 6, tzinfo=timezone.utc)
    view = credits.transaction_view(
        {
            "id": 7,
            "user_id": "user_alpha",
            "action": "usage",
            "delta": -3,
            "balance_after": 97,
            "reason": None,
            "purpose": "resume_selection",
            "model": "model-x",
            "total_tokens": 2500,
            "usage_event_id": 12,
            "created_at": created.replace(tzinfo=None),
            "prompt": "secret prompt",
            "answer": "secret answer",
            "api_key": "secret-key",
        }
    )
    assert view == {
        "id": 7,
        "user_id": "user_alpha",
        "action": "usage",
        "delta": -3,
        "balance_after": 97,
        "reason": None,
        "purpose": "resume_selection",
        "model": "model-x",
        "total_tokens": 2500,
        "usage_event_id": 12,
        "created_at": "2026-02-03T04:05:06+00:00",
    }
    assert set(view) == {
        "id",
        "user_id",
        "action",
        "delta",
        "balance_after",
        "reason",
        "purpose",
        "model",
        "total_tokens",
        "usage_event_id",
        "created_at",
    }


def _usage_row(
    *,
    purpose="resume_selection",
    model="model-x",
    total_tokens=2500,
    outcome="ok",
):
    return {
        "time": "2026-03-04T05:06:07+00:00",
        "purpose": purpose,
        "model": model,
        "attempts": 1,
        "outcome": outcome,
        "prompt_tokens": total_tokens // 2,
        "completion_tokens": total_tokens - total_tokens // 2,
        "tokens_estimated": False,
        "total_tokens": total_tokens,
        "reasoning_tokens": None,
        "cached_tokens": None,
        "latency_ms": 12,
        "provider": "provider-x",
        "outcome_reason": None,
        "cost": None,
        "currency": None,
    }


def test_insert_llm_usage_keeps_own_transaction_and_returns_none():
    row = _usage_row()
    assert database.insert_llm_usage(row) is None
    usage = db_helpers.usage_rows()
    assert len(usage) == 1
    assert usage[0]["purpose"] == "resume_selection"
    assert usage[0]["model"] == "model-x"
    assert usage[0]["total_tokens"] == 2500
    assert usage[0]["outcome"] == "ok"
    assert usage[0]["provider"] == "provider-x"


def test_successful_charge_updates_wallet_and_writes_related_usage_row():
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)

    assert credits.record_usage_and_charge(
        user_id=uid, usage_row=_usage_row()
    ) is None

    wallets = db_helpers.wallet_rows()
    assert len(wallets) == 1
    assert wallets[0]["balance"] == 97

    usage = db_helpers.usage_rows()
    assert len(usage) == 1
    assert usage[0]["purpose"] == "resume_selection"
    assert usage[0]["model"] == "model-x"
    assert usage[0]["total_tokens"] == 2500

    transactions = db_helpers.credit_transaction_rows(uid)
    assert [row["action"] for row in transactions] == ["signup", "usage"]
    charge = transactions[1]
    assert charge["delta"] == -3
    assert charge["balance_after"] == 97
    assert charge["purpose"] == "resume_selection"
    assert charge["model"] == "model-x"
    assert charge["total_tokens"] == 2500
    assert charge["usage_event_id"] == usage[0]["id"]
    assert charge["reason"] is None


def test_charge_amount_uses_ceiling_and_at_least_one_credit():
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    expected = [(0, 1), (1, 1), (999, 1), (1000, 1), (1001, 2), (2500, 3)]
    balance = 100
    for index, (tokens, cost) in enumerate(expected):
        credits.record_usage_and_charge(
            user_id=uid,
            usage_row=_usage_row(total_tokens=tokens, model=f"model-{index}"),
        )
        balance -= cost
        assert db_helpers.wallet_rows()[0]["balance"] == balance
    transactions = db_helpers.credit_transaction_rows(uid)[1:]
    assert [row["delta"] for row in transactions] == [
        -cost for _, cost in expected
    ]
    assert [row["balance_after"] for row in transactions] == [
        100 - sum(cost for _, cost in expected[: i + 1])
        for i in range(len(expected))
    ]
    assert transactions[0]["total_tokens"] == 0


def test_charge_may_take_balance_negative_then_admission_blocks():
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    _insert_wallet(uid, 2)

    credits.record_usage_and_charge(user_id=uid, usage_row=_usage_row())

    assert db_helpers.wallet_rows()[0]["balance"] == -1
    charge = db_helpers.credit_transaction_rows(uid)[-1]
    assert charge["delta"] == -3
    assert charge["balance_after"] == -1

    with pytest.raises(InsufficientCredits) as info:
        credits.ensure_can_call(uid)
    assert info.value.details == {"balance": -1, "required": 1}
    assert db_helpers.wallet_rows()[0]["balance"] == -1


def test_injected_usage_insert_failure_rolls_back_balance_and_ledger(monkeypatch):
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    before_digest = db_helpers.business_digest()

    def boom(*args, **kwargs):
        raise RuntimeError("injected usage insert failure")

    monkeypatch.setattr(credits, "_insert_usage_row", boom)
    with pytest.raises(RuntimeError, match="injected usage insert failure"):
        credits.record_usage_and_charge(user_id=uid, usage_row=_usage_row())

    assert db_helpers.wallet_rows()[0]["balance"] == 100
    assert [row["action"] for row in db_helpers.credit_transaction_rows(uid)] == [
        "signup"
    ]
    assert db_helpers.usage_rows() == []
    assert db_helpers.business_digest() == before_digest


def test_injected_balance_update_failure_rolls_back_usage_and_ledger(monkeypatch):
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    before_digest = db_helpers.business_digest()

    def boom(*args, **kwargs):
        raise RuntimeError("injected balance update failure")

    monkeypatch.setattr(credits, "_deduct_balance", boom)
    with pytest.raises(RuntimeError, match="injected balance update failure"):
        credits.record_usage_and_charge(user_id=uid, usage_row=_usage_row())

    assert db_helpers.wallet_rows()[0]["balance"] == 100
    assert [row["action"] for row in db_helpers.credit_transaction_rows(uid)] == [
        "signup"
    ]
    assert db_helpers.usage_rows() == []
    assert db_helpers.business_digest() == before_digest


def test_injected_ledger_insert_failure_rolls_back_usage_and_balance(monkeypatch):
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    before_digest = db_helpers.business_digest()

    def boom(*args, **kwargs):
        raise RuntimeError("injected ledger insert failure")

    monkeypatch.setattr(credits, "_insert_usage_transaction", boom)
    with pytest.raises(RuntimeError, match="injected ledger insert failure"):
        credits.record_usage_and_charge(user_id=uid, usage_row=_usage_row())

    assert db_helpers.wallet_rows()[0]["balance"] == 100
    assert [row["action"] for row in db_helpers.credit_transaction_rows(uid)] == [
        "signup"
    ]
    assert db_helpers.usage_rows() == []
    assert db_helpers.business_digest() == before_digest


def test_duplicate_usage_event_id_is_rejected_by_partial_unique_index(monkeypatch):
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    credits.record_usage_and_charge(user_id=uid, usage_row=_usage_row())
    first_usage_id = db_helpers.usage_rows()[0]["id"]
    assert db_helpers.wallet_rows()[0]["balance"] == 97

    monkeypatch.setattr(
        credits, "_insert_usage_row", lambda connection, row: first_usage_id
    )
    with pytest.raises(Exception) as info:
        credits.record_usage_and_charge(user_id=uid, usage_row=_usage_row())
    assert "credit_transactions_usage_event_id_key" in str(info.value)
    assert db_helpers.wallet_rows()[0]["balance"] == 97
    transactions = db_helpers.credit_transaction_rows(uid)
    assert [row["action"] for row in transactions] == ["signup", "usage"]
    assert len(db_helpers.usage_rows()) == 1


def test_concurrent_successful_charges_do_not_lose_updates():
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)
    workers = 10
    barrier = Barrier(workers)

    def charge(index):
        barrier.wait()
        credits.record_usage_and_charge(
            user_id=uid,
            usage_row=_usage_row(total_tokens=1500, model=f"model-{index}"),
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(charge, range(workers)))

    assert db_helpers.wallet_rows()[0]["balance"] == 100 - 2 * workers
    transactions = db_helpers.credit_transaction_rows(uid)
    assert [row["action"] for row in transactions] == ["signup"] + [
        "usage"
    ] * workers
    usage_transactions = transactions[1:]
    assert sum(-row["delta"] for row in usage_transactions) == 2 * workers
    assert [row["balance_after"] for row in usage_transactions] == [
        100 - 2 * (i + 1) for i in range(workers)
    ]
    usage_ids = [row["usage_event_id"] for row in usage_transactions]
    assert len(set(usage_ids)) == workers
    assert sorted(usage_ids) == [
        row["id"] for row in db_helpers.usage_rows()
    ]
    assert all(row["delta"] == -2 for row in usage_transactions)
    assert all(row["total_tokens"] == 1500 for row in usage_transactions)


def test_demo_account_records_usage_without_wallet_or_charge():
    demo = _create_demo()
    uid = demo["user_id"]

    credits.record_usage_and_charge(
        user_id=uid, usage_row=_usage_row(purpose="gap_fill", model="demo-model")
    )
    credits.record_usage_and_charge(
        user_id=uid, usage_row=_usage_row(purpose="gap_fill", model="demo-model")
    )

    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []
    usage = db_helpers.usage_rows()
    assert len(usage) == 2
    assert all(row["purpose"] == "gap_fill" for row in usage)
    assert all(row["model"] == "demo-model" for row in usage)


def test_record_usage_and_charge_unknown_account_writes_nothing():
    with pytest.raises(AccountNotFound) as info:
        credits.record_usage_and_charge(
            user_id="user_missing", usage_row=_usage_row()
        )
    assert info.value.code == "ACCOUNT_NOT_FOUND"
    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []
    assert db_helpers.usage_rows() == []


def _set_account_row(user_id, **values):
    assignments = ", ".join(f"{column} = %s" for column in values)
    params = [value for value in values.values()]
    with get_connection() as connection:
        connection.execute(
            f"UPDATE accounts SET {assignments} WHERE user_id = %s",
            (*params, user_id),
        )


def test_admin_credit_list_orders_opens_wallets_and_whitelists_fields():
    alpha = _create_account("alice", user_id="user_alpha")
    beta = _create_account("bob", user_id="user_beta")
    demo = _create_demo()
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    _set_account_row(
        alpha["user_id"],
        created_at=base,
        status="disabled",
        disabled_at=base,
        disabled_reason="hold",
    )
    _set_account_row(beta["user_id"], created_at=base + timedelta(days=1))
    _set_account_row(demo["user_id"], created_at=base + timedelta(days=1))
    accounts.record_session("alice", "sid-secret-alpha")

    result = credits.list_credit_accounts()

    assert set(result) == {"accounts", "total"}
    assert result["total"] == 3
    assert [item["user_id"] for item in result["accounts"]] == [
        "user_beta",
        "user_demo_showcase",
        "user_alpha",
    ]
    by_id = {item["user_id"]: item for item in result["accounts"]}
    for item in result["accounts"]:
        assert set(item) == {
            "user_id",
            "username",
            "status",
            "is_demo",
            "exempt",
            "balance",
            "created_at",
        }
        assert datetime.fromisoformat(item["created_at"]).tzinfo is not None
    assert by_id["user_alpha"] == {
        "user_id": "user_alpha",
        "username": "alice",
        "status": "disabled",
        "is_demo": False,
        "exempt": False,
        "balance": 100,
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    assert by_id["user_beta"]["balance"] == 100
    assert by_id["user_beta"]["exempt"] is False
    assert by_id["user_demo_showcase"]["is_demo"] is True
    assert by_id["user_demo_showcase"]["exempt"] is True
    assert by_id["user_demo_showcase"]["balance"] is None

    wallets = db_helpers.wallet_rows()
    assert sorted(row["user_id"] for row in wallets) == [
        "user_alpha",
        "user_beta",
    ]
    assert all(row["balance"] == 100 for row in wallets)
    transactions = db_helpers.credit_transaction_rows()
    assert sorted((row["user_id"], row["action"]) for row in transactions) == [
        ("user_alpha", "signup"),
        ("user_beta", "signup"),
    ]
    dumped = str(result)
    assert "password_hash" not in dumped
    assert "password_version" not in dumped
    assert "active_sessions" not in dumped
    assert "sid-secret-alpha" not in dumped
    alpha_row = db_helpers.account_rows()[0]
    assert alpha_row["user_id"] == "user_alpha"
    assert alpha_row["password_hash"] not in dumped

    repeated = credits.list_credit_accounts()
    assert repeated == result
    assert len(db_helpers.wallet_rows()) == 2
    assert len(db_helpers.credit_transaction_rows()) == 2


def test_admin_credit_list_rolls_back_all_wallet_openings_on_failure(monkeypatch):
    _create_account("alice", user_id="user_alpha")
    _create_account("bob", user_id="user_beta")
    original = credits._ensure_wallet
    calls = []

    def failing_on_second(connection, user_id):
        calls.append(user_id)
        if len(calls) == 2:
            raise RuntimeError("injected list failure")
        return original(connection, user_id)

    monkeypatch.setattr(credits, "_ensure_wallet", failing_on_second)
    with pytest.raises(RuntimeError, match="injected list failure"):
        credits.list_credit_accounts()

    assert len(calls) == 2
    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []


def test_admin_transaction_list_orders_by_time_then_id_and_filters():
    base = datetime(2026, 2, 1, tzinfo=timezone.utc)
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO credit_transactions (
                user_id, action, delta, balance_after, reason, purpose, model,
                total_tokens, usage_event_id, created_at
            ) VALUES
                ('user_a', 'signup', 100, 100, NULL, NULL, NULL, NULL, NULL, %s),
                ('user_a', 'usage', -3, 97, NULL, 'resume_selection', 'model-x',
                 2500, 11, %s),
                ('user_a', 'admin_adjust', 5, 102, 'top up', NULL, NULL, NULL,
                 NULL, %s),
                ('user_b', 'signup', 50, 50, NULL, NULL, NULL, NULL, NULL, %s)
            """,
            (base, base + timedelta(seconds=1), base + timedelta(seconds=1), base),
        )

    result = credits.list_credit_transactions()
    assert set(result) == {"transactions", "count"}
    assert result["count"] == 4
    assert [row["created_at"] for row in result["transactions"]] == [
        (base + timedelta(seconds=1)).isoformat(),
        (base + timedelta(seconds=1)).isoformat(),
        base.isoformat(),
        base.isoformat(),
    ]
    assert [row["action"] for row in result["transactions"]] == [
        "admin_adjust",
        "usage",
        "signup",
        "signup",
    ]
    assert all(
        set(row) == {
            "id",
            "user_id",
            "action",
            "delta",
            "balance_after",
            "reason",
            "purpose",
            "model",
            "total_tokens",
            "usage_event_id",
            "created_at",
        }
        for row in result["transactions"]
    )
    usage = result["transactions"][1]
    assert usage["delta"] == -3
    assert usage["purpose"] == "resume_selection"
    assert usage["model"] == "model-x"
    assert usage["total_tokens"] == 2500
    assert usage["usage_event_id"] == 11

    filtered = credits.list_credit_transactions(user_id="user_a")
    assert filtered["count"] == 3
    assert all(row["user_id"] == "user_a" for row in filtered["transactions"])
    assert credits.list_credit_transactions(user_id="user_missing") == {
        "transactions": [],
        "count": 0,
    }

    for limit in (0, 201, -1, "abc", True, 1.5, None):
        with pytest.raises(FluxCVException) as info:
            credits.list_credit_transactions(limit=limit)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "limit"}

    for bad_id in ("", "bad id", "a/b", "a" * 65, 123):
        with pytest.raises(FluxCVException) as info:
            credits.list_credit_transactions(user_id=bad_id)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "user_id"}

    dumped = str(result)
    assert "password" not in dumped
    assert ADMIN_TOKEN_SENTINEL not in dumped
    assert "prompt" not in dumped
    assert "answer" not in dumped


ADMIN_TOKEN_SENTINEL = "admin-token-must-not-leak"


def test_admin_transaction_list_default_limit_bounds_and_tie_order():
    base = datetime(2026, 3, 1, tzinfo=timezone.utc)
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO credit_transactions (
                user_id, action, delta, balance_after, created_at
            )
            SELECT 'user_many', 'admin_adjust', 1, 1,
                   %s + make_interval(secs => g)
            FROM generate_series(1, 60) AS g
            """,
            (base,),
        )
        connection.execute(
            """
            INSERT INTO credit_transactions (
                user_id, action, delta, balance_after, reason, created_at
            ) VALUES
                ('user_tie', 'admin_adjust', 1, 1, 'tie-1', %s),
                ('user_tie', 'admin_adjust', 2, 2, 'tie-2', %s),
                ('user_tie', 'admin_adjust', 3, 3, 'tie-3', %s)
            """,
            (base, base, base),
        )

    default = credits.list_credit_transactions()
    assert default["count"] == 50
    assert default["transactions"][0]["created_at"] == (
        base + timedelta(seconds=60)
    ).isoformat()

    one = credits.list_credit_transactions(limit=1)
    assert one["count"] == 1
    assert one["transactions"][0]["created_at"] == (
        base + timedelta(seconds=60)
    ).isoformat()
    max_limit = credits.list_credit_transactions(limit=200)
    assert max_limit["count"] == 63
    assert len(max_limit["transactions"]) == 63

    ties = credits.list_credit_transactions(user_id="user_tie", limit=2)
    assert [row["reason"] for row in ties["transactions"]] == [
        "tie-3",
        "tie-2",
    ]
    all_ties = credits.list_credit_transactions(user_id="user_tie")
    assert [row["reason"] for row in all_ties["transactions"]] == [
        "tie-3",
        "tie-2",
        "tie-1",
    ]


def test_adjust_credits_opens_wallet_and_writes_admin_adjust_atomically():
    user = _create_account()
    uid = user["user_id"]

    result = credits.adjust_user_credits(uid, 50, "  trial plan A  ")

    assert set(result) == {"success", "balance", "transaction"}
    assert result["success"] is True
    assert result["balance"] == 150
    transaction = result["transaction"]
    assert set(transaction) == {
        "id",
        "user_id",
        "action",
        "delta",
        "balance_after",
        "reason",
        "purpose",
        "model",
        "total_tokens",
        "usage_event_id",
        "created_at",
    }
    assert transaction["user_id"] == uid
    assert transaction["action"] == "admin_adjust"
    assert transaction["delta"] == 50
    assert transaction["balance_after"] == 150
    assert transaction["reason"] == "trial plan A"
    assert transaction["purpose"] is None
    assert transaction["model"] is None
    assert transaction["total_tokens"] is None
    assert transaction["usage_event_id"] is None
    assert datetime.fromisoformat(transaction["created_at"]).tzinfo is not None

    wallets = db_helpers.wallet_rows()
    assert [(row["user_id"], row["balance"]) for row in wallets] == [(uid, 150)]
    rows = db_helpers.credit_transaction_rows(uid)
    assert [row["action"] for row in rows] == ["signup", "admin_adjust"]
    assert rows[0]["delta"] == 100
    assert rows[0]["balance_after"] == 100
    assert rows[1]["delta"] == 50
    assert rows[1]["balance_after"] == 150
    assert rows[1]["reason"] == "trial plan A"


def test_adjust_credits_negative_and_positive_from_negative():
    user = _create_account()
    uid = user["user_id"]
    assert credits.get_balance(uid)["balance"] == 100

    decreased = credits.adjust_user_credits(uid, -30, "manual deduction")
    assert decreased["balance"] == 70
    assert decreased["transaction"]["delta"] == -30
    assert decreased["transaction"]["balance_after"] == 70

    _insert_wallet(uid, -5)
    positive = credits.adjust_user_credits(uid, 2, "small repair")
    assert positive["balance"] == -3
    assert positive["transaction"]["balance_after"] == -3
    assert db_helpers.wallet_rows()[0]["balance"] == -3
    with pytest.raises(InsufficientCredits):
        credits.ensure_can_call(uid)

    repaired = credits.adjust_user_credits(uid, 4, "restore access")
    assert repaired["balance"] == 1
    assert credits.ensure_can_call(uid) is None
    actions = [row["action"] for row in db_helpers.credit_transaction_rows(uid)]
    assert actions == ["signup", "admin_adjust", "admin_adjust", "admin_adjust"]


def test_adjust_credits_rejects_invalid_inputs_without_touching_wallet():
    user = _create_account()
    uid = user["user_id"]

    for bad_id in ("", "bad id", "a" * 65, 123, None):
        with pytest.raises(FluxCVException) as info:
            credits.adjust_user_credits(bad_id, 5, "reason")
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "user_id"}

    for delta in (0, 1_000_001, -1_000_001, True, False, 1.5, "5", None):
        with pytest.raises(FluxCVException) as info:
            credits.adjust_user_credits(uid, delta, "reason")
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "delta"}

    for reason in ("", "   ", "a" * 201, None, 123):
        with pytest.raises(FluxCVException) as info:
            credits.adjust_user_credits(uid, 5, reason)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "reason"}

    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []


def test_adjust_credits_allows_trimmed_200_char_reason_and_max_delta():
    user = _create_account()
    uid = user["user_id"]
    reason = "x" * 200
    result = credits.adjust_user_credits(uid, 1_000_000, f"  {reason}  ")
    assert result["balance"] == 1_000_100
    assert result["transaction"]["reason"] == reason
    negative = credits.adjust_user_credits(uid, -1_000_000, "full deduction")
    assert negative["balance"] == 100
    assert negative["transaction"]["delta"] == -1_000_000


def test_adjust_credits_rejects_unknown_and_demo_accounts():
    _create_demo()
    with pytest.raises(AccountNotFound) as missing:
        credits.adjust_user_credits("user_missing", 5, "reason")
    assert missing.value.status_code == 404
    assert missing.value.code == "ACCOUNT_NOT_FOUND"

    with pytest.raises(DemoAccountProtected) as demo:
        credits.adjust_user_credits(accounts.DEMO_USER_ID, 5, "reason")
    assert demo.value.status_code == 409
    assert demo.value.code == "DEMO_ACCOUNT_PROTECTED"
    assert demo.value.message == "\u6f14\u793a\u8d26\u53f7\u4e0d\u53ef\u8c03\u6574\u79ef\u5206"
    assert demo.value.details == {"user_id": accounts.DEMO_USER_ID}
    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []


def test_adjust_credits_rejects_reduction_below_zero_for_existing_wallet():
    user = _create_account()
    uid = user["user_id"]
    credits.ensure_can_call(uid)

    with pytest.raises(FluxCVException) as info:
        credits.adjust_user_credits(uid, -101, "too much")

    assert info.value.status_code == 422
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.details == {"field": "delta"}
    assert db_helpers.wallet_rows()[0]["balance"] == 100
    assert [row["action"] for row in db_helpers.credit_transaction_rows(uid)] == [
        "signup"
    ]
    # Reducing exactly to zero is allowed (only negative balances are refused).
    zeroed = credits.adjust_user_credits(uid, -100, "exact deduction")
    assert zeroed["balance"] == 0


def test_adjust_credits_reduction_below_zero_rolls_back_first_time_wallet_open():
    user = _create_account()
    uid = user["user_id"]

    with pytest.raises(FluxCVException) as info:
        credits.adjust_user_credits(uid, -101, "too much")

    assert info.value.status_code == 422
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.details == {"field": "delta"}
    assert db_helpers.wallet_rows() == []
    assert db_helpers.credit_transaction_rows() == []


@pytest.mark.parametrize("initialized", [False, True])
def test_adjust_credits_injected_ledger_failure_rolls_back_wallet_and_signup(
    monkeypatch, initialized
):
    user = _create_account()
    uid = user["user_id"]
    if initialized:
        assert credits.get_balance(uid) == {"balance": 100, "exempt": False}
    real_get_connection = credits.get_connection

    class FailingConnection:
        def __init__(self, wrapped):
            self._wrapped = wrapped

        def execute(self, sql, *args, **kwargs):
            if "INSERT INTO credit_transactions" in sql and "admin_adjust" in sql:
                raise RuntimeError("injected adjust ledger failure")
            return self._wrapped.execute(sql, *args, **kwargs)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

    @contextmanager
    def patched_get_connection():
        with real_get_connection() as connection:
            yield FailingConnection(connection)

    monkeypatch.setattr(credits, "get_connection", patched_get_connection)
    with pytest.raises(RuntimeError, match="injected adjust ledger failure"):
        credits.adjust_user_credits(uid, 50, "injected failure")

    monkeypatch.setattr(credits, "get_connection", real_get_connection)
    if initialized:
        assert [
            (row["user_id"], row["balance"]) for row in db_helpers.wallet_rows()
        ] == [(uid, 100)]
        assert [
            (row["action"], row["delta"], row["balance_after"])
            for row in db_helpers.credit_transaction_rows(uid)
        ] == [("signup", 100, 100)]
    else:
        assert db_helpers.wallet_rows() == []
        assert db_helpers.credit_transaction_rows(uid) == []
