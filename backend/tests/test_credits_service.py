"""Credit service wallet, balance admission and view tests (change credits-billing)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import pytest
from pydantic import ValidationError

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
