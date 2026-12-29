"""Credit API and admin credit ops route tests (change credits-billing, task 2.4)."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.connection import get_connection
from app.main import app
from app.services import accounts
from db_helpers import (
    credit_transaction_rows,
    ensure_wallet,
    wallet_rows,
)

PASSWORD = "super-secret-1"
ADMIN = "/api/admin"
ADMIN_TOKEN = "test-admin-token-fixture"

BALANCE_URL = "/api/credits/balance"
ACCOUNTS_URL = f"{ADMIN}/credits"
TRANSACTIONS_URL = f"{ADMIN}/credit-transactions"
ADJUST_URL = f"{ADMIN}/credits/adjust"

ACCOUNT_VIEW_KEYS = {
    "user_id",
    "username",
    "status",
    "is_demo",
    "exempt",
    "balance",
    "created_at",
}
TRANSACTION_KEYS = {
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


@pytest.fixture
def raw_client():
    return TestClient(app)


def _login_demo(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    accounts.create_account(
        "demo",
        PASSWORD,
        user_id=accounts.DEMO_USER_ID,
        is_demo=True,
    )
    raw = TestClient(app)
    resp = raw.post(
        "/api/auth/login", json={"username": "demo", "password": PASSWORD}
    )
    assert resp.status_code == 200, resp.text
    client = TestClient(
        app,
        headers={"Authorization": f"Bearer {resp.json()['token']}"},
    )
    return client, accounts.DEMO_USER_ID


def _register_session(raw_client, username="alice"):
    resp = raw_client.post(
        "/api/auth/register",
        json={"username": username, "password": PASSWORD},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return body["token"], body["user_id"]


def _set_account_row(user_id, **values):
    assignments = ", ".join(f"{column} = %s" for column in values)
    with get_connection() as connection:
        connection.execute(
            f"UPDATE accounts SET {assignments} WHERE user_id = %s",
            (*values.values(), user_id),
        )


def _insert_transactions(rows):
    with get_connection() as connection:
        for row in rows:
            connection.execute(
                """
                INSERT INTO credit_transactions (
                    user_id, action, delta, balance_after, reason, purpose,
                    model, total_tokens, usage_event_id, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                row,
            )


# ---- session face: GET /api/credits/balance ---------------------------------


def test_session_balance_requires_session_and_rejects_admin_token(raw_client):
    missing = raw_client.get(BALANCE_URL)
    assert missing.status_code == 401
    assert missing.json()["code"] == "UNAUTHORIZED"

    header = raw_client.get(BALANCE_URL, headers={"X-Admin-Token": ADMIN_TOKEN})
    assert header.status_code == 401
    assert header.json()["code"] == "UNAUTHORIZED"

    bearer = raw_client.get(
        BALANCE_URL, headers={"Authorization": f"Bearer {ADMIN_TOKEN}"}
    )
    assert bearer.status_code == 401
    assert bearer.json()["code"] == "UNAUTHORIZED"


def test_session_balance_first_read_opens_wallet_and_returns_only_own(
    auth_client, uid, make_user
):
    other, other_client = make_user()

    resp = auth_client.request(
        "GET",
        BALANCE_URL,
        params={"user_id": other["user_id"]},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body == {"balance": 100, "exempt": False}
    assert set(body) == {"balance", "exempt"}
    assert "password" not in resp.text
    assert ADMIN_TOKEN not in resp.text

    wallets = wallet_rows()
    assert [(row["user_id"], row["balance"]) for row in wallets] == [(uid, 100)]
    transactions = credit_transaction_rows(uid)
    assert len(transactions) == 1
    assert transactions[0]["action"] == "signup"
    assert transactions[0]["delta"] == 100
    assert transactions[0]["balance_after"] == 100
    assert credit_transaction_rows(other["user_id"]) == []

    again = auth_client.get(BALANCE_URL)
    assert again.status_code == 200
    assert again.json() == {"balance": 100, "exempt": False}
    assert len(wallet_rows()) == 1
    assert len(credit_transaction_rows(uid)) == 1

    own = other_client.get(BALANCE_URL)
    assert own.status_code == 200
    assert own.json() == {"balance": 100, "exempt": False}
    assert sorted(row["user_id"] for row in wallet_rows()) == sorted(
        [uid, other["user_id"]]
    )


def test_session_balance_ignores_other_user_id_in_body(auth_client, uid, make_user):
    other, _ = make_user()

    resp = auth_client.request(
        "GET",
        BALANCE_URL,
        json={"user_id": other["user_id"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"balance": 100, "exempt": False}
    assert [row["user_id"] for row in wallet_rows()] == [uid]
    assert credit_transaction_rows(other["user_id"]) == []


def test_session_balance_demo_returns_exempt_without_wallet(monkeypatch):
    demo_client, demo_uid = _login_demo(monkeypatch)

    resp = demo_client.get(BALANCE_URL)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body == {"balance": None, "exempt": True}
    assert set(body) == {"balance", "exempt"}
    assert wallet_rows() == []
    assert credit_transaction_rows(demo_uid) == []


def test_session_balance_disabled_and_deleted_sessions_rejected(raw_client):
    token, uid = _register_session(raw_client, "alice_disabled")
    accounts.disable_account(uid, "policy hold")
    disabled = raw_client.get(
        BALANCE_URL, headers={"Authorization": f"Bearer {token}"}
    )
    assert disabled.status_code == 401
    assert disabled.json()["code"] == "UNAUTHORIZED"

    token2, uid2 = _register_session(raw_client, "bob_deleted")
    accounts.delete_account(uid2, "user request")
    deleted = raw_client.get(
        BALANCE_URL, headers={"Authorization": f"Bearer {token2}"}
    )
    assert deleted.status_code == 401
    assert deleted.json()["code"] == "UNAUTHORIZED"

    assert wallet_rows() == []
    assert credit_transaction_rows() == []


# ---- ops face: GET /api/admin/credits --------------------------------------


def test_admin_credits_list_orders_whitelists_and_opens_wallets(client):
    alpha = accounts.create_account("alice", PASSWORD, user_id="user_alpha")
    beta = accounts.create_account("bob", PASSWORD, user_id="user_beta")
    demo = accounts.create_account(
        "demo",
        PASSWORD,
        user_id=accounts.DEMO_USER_ID,
        is_demo=True,
    )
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

    resp = client.get(ACCOUNTS_URL)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {"accounts", "total"}
    assert body["total"] == 3
    assert [item["user_id"] for item in body["accounts"]] == [
        "user_beta",
        "user_demo_showcase",
        "user_alpha",
    ]
    for item in body["accounts"]:
        assert set(item) == ACCOUNT_VIEW_KEYS
        assert datetime.fromisoformat(item["created_at"]).tzinfo is not None
    by_id = {item["user_id"]: item for item in body["accounts"]}
    assert by_id["user_alpha"]["username"] == "alice"
    assert by_id["user_alpha"]["status"] == "disabled"
    assert by_id["user_alpha"]["is_demo"] is False
    assert by_id["user_alpha"]["exempt"] is False
    assert by_id["user_alpha"]["balance"] == 100
    assert by_id["user_beta"]["balance"] == 100
    assert by_id["user_beta"]["exempt"] is False
    assert by_id["user_demo_showcase"]["is_demo"] is True
    assert by_id["user_demo_showcase"]["exempt"] is True
    assert by_id["user_demo_showcase"]["balance"] is None

    wallets = wallet_rows()
    assert sorted(row["user_id"] for row in wallets) == [
        "user_alpha",
        "user_beta",
    ]
    assert all(row["balance"] == 100 for row in wallets)
    transactions = credit_transaction_rows()
    assert sorted((row["user_id"], row["action"]) for row in transactions) == [
        ("user_alpha", "signup"),
        ("user_beta", "signup"),
    ]
    assert "password_hash" not in resp.text
    assert "password_version" not in resp.text
    assert "active_sessions" not in resp.text
    assert "sid-secret-alpha" not in resp.text
    assert ADMIN_TOKEN not in resp.text
    alpha_row = [row for row in accounts.list_accounts() if row["user_id"] == "user_alpha"][0]
    assert alpha_row["username"] == "alice"

    repeated = client.get(ACCOUNTS_URL)
    assert repeated.status_code == 200
    assert repeated.json() == body
    assert len(wallet_rows()) == 2
    assert len(credit_transaction_rows()) == 2


# ---- ops face: GET /api/admin/credit-transactions --------------------------


def test_admin_transactions_orders_limits_filters_and_validates(client):
    base = datetime(2026, 2, 1, tzinfo=timezone.utc)
    rows = [
        ("user_a", "signup", 100, 100, None, None, None, None, None, base),
        (
            "user_a",
            "usage",
            -3,
            97,
            None,
            "resume_selection",
            "model-x",
            2500,
            11,
            base + timedelta(seconds=1),
        ),
        (
            "user_a",
            "admin_adjust",
            5,
            102,
            "top up",
            None,
            None,
            None,
            None,
            base + timedelta(seconds=1),
        ),
        ("user_b", "signup", 50, 50, None, None, None, None, None, base),
    ]
    for index in range(53):
        rows.append(
            (
                "user_bulk",
                "admin_adjust",
                1,
                index + 1,
                f"bulk-{index}",
                None,
                None,
                None,
                None,
                base + timedelta(seconds=2 + index),
            )
        )
    _insert_transactions(rows)

    default = client.get(TRANSACTIONS_URL)
    assert default.status_code == 200, default.text
    body = default.json()
    assert set(body) == {"transactions", "count"}
    assert body["count"] == 50
    created = [row["created_at"] for row in body["transactions"]]
    assert created == sorted(created, reverse=True)
    assert body["transactions"][0]["reason"] == "bulk-52"
    assert all(set(row) == TRANSACTION_KEYS for row in body["transactions"])
    assert "password" not in default.text.lower()
    assert "prompt" not in default.text.lower()
    assert "answer" not in default.text.lower()
    assert ADMIN_TOKEN not in default.text

    one = client.get(TRANSACTIONS_URL, params={"limit": 1})
    assert one.status_code == 200
    assert one.json()["count"] == 1
    assert one.json()["transactions"][0]["reason"] == "bulk-52"

    maxed = client.get(TRANSACTIONS_URL, params={"limit": 200})
    assert maxed.status_code == 200
    assert maxed.json()["count"] == 57
    # user_a's two rows share a timestamp: same-time ties sort by id descending.
    user_a_rows = [
        row for row in maxed.json()["transactions"] if row["user_id"] == "user_a"
    ]
    assert [row["action"] for row in user_a_rows] == ["admin_adjust", "usage", "signup"]
    assert user_a_rows[0]["delta"] == 5
    assert user_a_rows[1]["usage_event_id"] == 11
    assert user_a_rows[1]["purpose"] == "resume_selection"
    assert user_a_rows[1]["model"] == "model-x"
    assert user_a_rows[1]["total_tokens"] == 2500

    filtered = client.get(TRANSACTIONS_URL, params={"user_id": "user_a"})
    assert filtered.status_code == 200
    assert filtered.json()["count"] == 3
    assert all(row["user_id"] == "user_a" for row in filtered.json()["transactions"])

    missing = client.get(TRANSACTIONS_URL, params={"user_id": "user_missing"})
    assert missing.status_code == 200
    assert missing.json() == {"transactions": [], "count": 0}

    for limit in (0, 201, -1, "abc"):
        bad = client.get(TRANSACTIONS_URL, params={"limit": limit})
        assert bad.status_code == 422, limit
        assert "transactions" not in bad.json()

    invalid = client.get(TRANSACTIONS_URL, params={"user_id": "bad id"})
    assert invalid.status_code == 422
    body = invalid.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"] == {"field": "user_id"}
    assert "transactions" not in body


# ---- ops face: POST /api/admin/credits/adjust -------------------------------


def test_admin_adjust_positive_negative_and_first_open(client):
    user = accounts.create_account("alice", PASSWORD)
    uid = user["user_id"]

    positive = client.post(
        ADJUST_URL,
        json={"user_id": uid, "delta": 50, "reason": "  体验套餐 A  "},
    )
    assert positive.status_code == 200, positive.text
    body = positive.json()
    assert set(body) == {"success", "balance", "transaction"}
    assert body["success"] is True
    assert body["balance"] == 150
    tx = body["transaction"]
    assert set(tx) == TRANSACTION_KEYS
    assert tx["user_id"] == uid
    assert tx["action"] == "admin_adjust"
    assert tx["delta"] == 50
    assert tx["balance_after"] == 150
    assert tx["reason"] == "体验套餐 A"
    assert tx["purpose"] is None
    assert tx["model"] is None
    assert tx["total_tokens"] is None
    assert tx["usage_event_id"] is None
    assert datetime.fromisoformat(tx["created_at"]).tzinfo is not None

    wallets = wallet_rows()
    assert [(row["user_id"], row["balance"]) for row in wallets] == [(uid, 150)]
    transactions = credit_transaction_rows(uid)
    assert [row["action"] for row in transactions] == ["signup", "admin_adjust"]
    assert transactions[0]["delta"] == 100
    assert transactions[1]["delta"] == 50
    assert transactions[1]["balance_after"] == 150

    negative = client.post(
        ADJUST_URL,
        json={"user_id": uid, "delta": -30, "reason": "退款"},
    )
    assert negative.status_code == 200, negative.text
    neg_body = negative.json()
    assert neg_body["success"] is True
    assert neg_body["balance"] == 120
    assert neg_body["transaction"]["delta"] == -30
    assert neg_body["transaction"]["balance_after"] == 120
    assert neg_body["transaction"]["reason"] == "退款"
    assert wallet_rows()[0]["balance"] == 120
    assert [row["action"] for row in credit_transaction_rows(uid)] == [
        "signup",
        "admin_adjust",
        "admin_adjust",
    ]

    other = accounts.create_account("bob", PASSWORD)
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO credit_wallets (user_id, balance) VALUES (%s, %s)",
            (other["user_id"], -5),
        )
    from_negative = client.post(
        ADJUST_URL,
        json={"user_id": other["user_id"], "delta": 2, "reason": "补发"},
    )
    assert from_negative.status_code == 200, from_negative.text
    assert from_negative.json()["balance"] == -3
    assert from_negative.json()["transaction"]["balance_after"] == -3


def test_admin_adjust_reduction_below_zero_rolls_back(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_SIGNUP_CREDITS", 10)
    user = accounts.create_account("alice", PASSWORD)
    uid = user["user_id"]

    first = client.post(
        ADJUST_URL, json={"user_id": uid, "delta": -20, "reason": "扣减"}
    )
    assert first.status_code == 422
    body = first.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"] == {"field": "delta"}
    assert wallet_rows() == []
    assert credit_transaction_rows(uid) == []

    ensure_wallet(uid, 10)
    second = client.post(
        ADJUST_URL, json={"user_id": uid, "delta": -20, "reason": "扣减"}
    )
    assert second.status_code == 422
    assert second.json()["code"] == "VALIDATION_ERROR"
    assert second.json()["details"] == {"field": "delta"}
    assert wallet_rows()[0]["balance"] == 10
    assert [row["action"] for row in credit_transaction_rows(uid)] == ["signup"]
    assert credit_transaction_rows(uid)[0]["delta"] == 10


def test_admin_adjust_validation_unknown_and_demo(client):
    user = accounts.create_account("alice", PASSWORD)
    uid = user["user_id"]
    accounts.create_account(
        "demo",
        PASSWORD,
        user_id=accounts.DEMO_USER_ID,
        is_demo=True,
    )

    missing = client.post(
        ADJUST_URL,
        json={"user_id": "user_missing", "delta": 5, "reason": "ok"},
    )
    assert missing.status_code == 404
    assert missing.json()["code"] == "ACCOUNT_NOT_FOUND"

    bad_id = client.post(
        ADJUST_URL,
        json={"user_id": "bad id", "delta": 5, "reason": "ok"},
    )
    assert bad_id.status_code == 422
    assert bad_id.json()["code"] == "VALIDATION_ERROR"
    assert bad_id.json()["details"] == {"field": "user_id"}

    for delta in (0, 1_000_001, -1_000_001):
        resp = client.post(
            ADJUST_URL,
            json={"user_id": uid, "delta": delta, "reason": "ok"},
        )
        assert resp.status_code == 422, delta
        assert resp.json()["code"] == "VALIDATION_ERROR"
        assert resp.json()["details"] == {"field": "delta"}

    for delta in (True, 1.5, "5", None):
        resp = client.post(
            ADJUST_URL,
            json={"user_id": uid, "delta": delta, "reason": "ok"},
        )
        assert resp.status_code == 422, delta
        assert "detail" in resp.json()

    missing_delta = client.post(
        ADJUST_URL, json={"user_id": uid, "reason": "ok"}
    )
    assert missing_delta.status_code == 422
    assert "detail" in missing_delta.json()

    extra = client.post(
        ADJUST_URL,
        json={"user_id": uid, "delta": 5, "reason": "ok", "extra": 1},
    )
    assert extra.status_code == 422
    assert "detail" in extra.json()

    for reason in ("   ", "x" * 201):
        resp = client.post(
            ADJUST_URL,
            json={"user_id": uid, "delta": 5, "reason": reason},
        )
        assert resp.status_code == 422, reason
        assert resp.json()["code"] == "VALIDATION_ERROR"
        assert resp.json()["details"] == {"field": "reason"}

    demo = client.post(
        ADJUST_URL,
        json={"user_id": accounts.DEMO_USER_ID, "delta": 5, "reason": "ok"},
    )
    assert demo.status_code == 409
    body = demo.json()
    assert body["code"] == "DEMO_ACCOUNT_PROTECTED"
    assert body["message"] == "演示账号不可调整积分"
    assert body["details"] == {"user_id": accounts.DEMO_USER_ID}

    # No invalid request opened a wallet or wrote a ledger row.
    assert wallet_rows() == []
    assert credit_transaction_rows() == []


# ---- ops face gate, auth ordering and unset token --------------------------


def test_admin_credit_routes_refuse_missing_wrong_and_session_credentials(raw_client):
    session_token, _ = _register_session(raw_client, "alice_dev")
    routes = (
        ("GET", ACCOUNTS_URL, None),
        ("GET", TRANSACTIONS_URL, None),
        ("POST", ADJUST_URL, {"user_id": "user_x", "delta": 1, "reason": "ok"}),
    )
    for method, url, payload in routes:
        kwargs = {"json": payload} if payload is not None else {}
        missing = raw_client.request(method, url, **kwargs)
        assert missing.status_code == 401, f"{method} {url}"
        assert missing.json()["code"] == "UNAUTHORIZED"
        wrong = raw_client.request(
            method, url, headers={"X-Admin-Token": "wrong-token"}, **kwargs
        )
        assert wrong.status_code == 401, f"{method} {url}"
        assert wrong.json()["code"] == "UNAUTHORIZED"
        session = raw_client.request(
            method,
            url,
            headers={"Authorization": f"Bearer {session_token}"},
            **kwargs,
        )
        assert session.status_code == 401, f"{method} {url}"
        assert session.json()["code"] == "UNAUTHORIZED"

    for headers in ({}, {"X-Admin-Token": "wrong-token"}):
        malformed = raw_client.post(
            ADJUST_URL,
            content=b"{bad",
            headers={"Content-Type": "application/json", **headers},
        )
        assert malformed.status_code == 401
        assert malformed.json()["code"] == "UNAUTHORIZED"


def test_admin_credit_routes_return_503_when_admin_token_unset(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", None)
    raw = TestClient(app)
    routes = (
        ("GET", ACCOUNTS_URL, None),
        ("GET", TRANSACTIONS_URL, None),
        ("POST", ADJUST_URL, {"user_id": "user_x", "delta": 1, "reason": "ok"}),
    )
    for method, url, payload in routes:
        kwargs = {"json": payload} if payload is not None else {}
        resp = raw.request(
            method, url, headers={"X-Admin-Token": ADMIN_TOKEN}, **kwargs
        )
        assert resp.status_code == 503, f"{method} {url}"
        assert resp.json()["code"] == "ADMIN_TOKEN_NOT_CONFIGURED"


def test_admin_credit_routes_accept_admin_token(client):
    accounts.create_account("alice", PASSWORD)
    assert client.get(ACCOUNTS_URL).status_code == 200
    assert client.get(TRANSACTIONS_URL).status_code == 200
    missing = client.post(
        ADJUST_URL,
        json={"user_id": "user_missing", "delta": 1, "reason": "ok"},
    )
    assert missing.status_code == 404
    assert missing.json()["code"] == "ACCOUNT_NOT_FOUND"
