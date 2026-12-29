"""Account governance service tests (change account-governance, AC1-AC8)."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.connection import get_connection, jsonb
from app.exceptions import (
    AccountNotFound,
    DemoAccountProtected,
    FluxCVException,
)
from app.main import app
from app.services import accounts

PASSWORD = "super-secret-1"
ADMIN_TOKEN = "test-admin-token-fixture"
ADMIN = "/api/admin"


def _account_row(user_id):
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM accounts WHERE user_id = %s", (user_id,)
        ).fetchone()


def _events(user_id=None):
    with get_connection() as connection:
        if user_id is None:
            return list(
                connection.execute(
                    "SELECT * FROM account_events ORDER BY id"
                ).fetchall()
            )
        return list(
            connection.execute(
                "SELECT * FROM account_events WHERE user_id = %s ORDER BY id",
                (user_id,),
            ).fetchall()
        )


def _listed_account(user_id):
    matches = [
        item
        for item in accounts.list_accounts()
        if item["user_id"] == user_id
    ]
    assert len(matches) == 1
    return matches[0]


def _seed_business_rows(user_id, label="sample"):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO user_profiles (user_id, profile) VALUES (%s, %s)",
            (user_id, jsonb({"label": label})),
        )
        connection.execute(
            "INSERT INTO point_libraries (user_id, data) VALUES (%s, %s)",
            (user_id, jsonb({"label": label})),
        )
        connection.execute(
            "INSERT INTO point_library_backups (user_id, name, data) "
            "VALUES (%s, %s, %s)",
            (user_id, f"{user_id}-{label}.json", jsonb({"label": label})),
        )
        connection.execute(
            "INSERT INTO resume_snapshots (user_id, data) VALUES (%s, %s)",
            (user_id, jsonb({"label": label})),
        )
        connection.execute(
            "INSERT INTO credit_wallets (user_id, balance) VALUES (%s, 100) "
            "ON CONFLICT (user_id) DO NOTHING",
            (user_id,),
        )
        connection.execute(
            "INSERT INTO credit_transactions "
            "(user_id, action, delta, balance_after) "
            "VALUES (%s, 'signup', 100, 100)",
            (user_id,),
        )


def _business_rows_for(user_id):
    tables = (
        "user_profiles",
        "point_libraries",
        "point_library_backups",
        "resume_snapshots",
        "credit_wallets",
        "credit_transactions",
    )
    with get_connection() as connection:
        return {
            table: list(
                connection.execute(
                    f"SELECT * FROM {table} WHERE user_id = %s ORDER BY 1",
                    (user_id,),
                ).fetchall()
            )
            for table in tables
        }


def _set_account_row(user_id, **values):
    assignments = ", ".join(f"{column} = %s" for column in values)
    params = [
        jsonb(value) if column == "active_sessions" else value
        for column, value in values.items()
    ]
    with get_connection() as connection:
        connection.execute(
            f"UPDATE accounts SET {assignments} WHERE user_id = %s",
            (*params, user_id),
        )


def test_new_account_exposes_active_status_and_no_disable_info():
    created = accounts.create_account("alice", PASSWORD)

    assert created["status"] == "active"
    assert created["disabled_at"] is None
    assert created["disabled_reason"] is None

    row = _account_row(created["user_id"])
    assert row["status"] == "active"
    assert row["disabled_at"] is None
    assert row["disabled_reason"] is None

    found = accounts.find_account_by_user_id(created["user_id"])
    assert found["status"] == "active"
    assert found["disabled_at"] is None
    assert found["disabled_reason"] is None


def test_list_accounts_orders_and_whitelists_public_fields():
    first = accounts.create_account(
        "alice", PASSWORD, user_id="user_alpha"
    )
    second = accounts.create_account(
        "bob", PASSWORD, user_id="user_beta"
    )
    third = accounts.create_account(
        "carol", PASSWORD, user_id="user_gamma"
    )
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    _set_account_row(first["user_id"], created_at=base)
    _set_account_row(second["user_id"], created_at=base + timedelta(days=2))
    _set_account_row(third["user_id"], created_at=base + timedelta(days=1))
    accounts.record_session("alice", "sid-a1")
    accounts.record_session("alice", "sid-a2")
    disabled = accounts.disable_account(second["user_id"], "policy violation")

    listed = accounts.list_accounts()

    assert [item["user_id"] for item in listed] == [
        "user_beta",
        "user_gamma",
        "user_alpha",
    ]
    expected_keys = {
        "user_id",
        "username",
        "status",
        "is_demo",
        "created_at",
        "disabled_at",
        "disabled_reason",
        "active_session_count",
    }
    for item in listed:
        assert set(item) == expected_keys
        assert "password_hash" not in item
        assert "password_version" not in item
        assert "active_sessions" not in item

    alpha = next(item for item in listed if item["user_id"] == "user_alpha")
    assert alpha["status"] == "active"
    assert alpha["active_session_count"] == 2
    assert alpha["disabled_at"] is None
    assert alpha["disabled_reason"] is None

    beta = next(item for item in listed if item["user_id"] == "user_beta")
    assert beta["status"] == "disabled"
    assert beta["active_session_count"] == 0
    assert beta["disabled_reason"] == "policy violation"
    assert beta["disabled_at"] is not None
    assert beta == disabled["account"]
    assert _account_row(second["user_id"])["password_hash"] not in str(listed)


def test_list_account_events_orders_limits_and_validates():
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO account_events "
            "(user_id, username, action, reason, created_at) VALUES "
            "('user_tie', 'Tie', 'enable', 'first', '2026-01-01T00:00:00+00:00'), "
            "('user_tie', 'Tie', 'disable', 'second', '2026-01-01T00:00:00+00:00')"
        )
        for index in range(55):
            connection.execute(
                "INSERT INTO account_events "
                "(user_id, username, action, reason, created_at) VALUES "
                "('user_bulk', 'Bulk', 'enable', %s, %s)",
                (
                    f"bulk-{index}",
                    datetime(2026, 2, 1, tzinfo=timezone.utc)
                    + timedelta(seconds=index),
                ),
            )

    all_events = accounts.list_account_events(limit=200)
    assert len(all_events) == 57
    assert all_events[-2]["reason"] == "second"
    assert all_events[-1]["reason"] == "first"
    assert all_events[0]["reason"] == "bulk-54"
    assert set(all_events[0]) == {
        "id",
        "user_id",
        "username",
        "action",
        "reason",
        "created_at",
    }
    assert "password" not in str(all_events)
    assert datetime.fromisoformat(all_events[0]["created_at"]).tzinfo is not None

    default_events = accounts.list_account_events()
    assert len(default_events) == 50
    assert default_events[0]["reason"] == "bulk-54"
    assert default_events[-1]["reason"] == "bulk-5"

    limited = accounts.list_account_events(limit=3)
    assert [event["reason"] for event in limited] == [
        "bulk-54",
        "bulk-53",
        "bulk-52",
    ]

    for invalid in (0, 201, -1, "abc", True, None):
        with pytest.raises(FluxCVException) as info:
            accounts.list_account_events(limit=invalid)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "limit"}


def test_disable_account_updates_state_sessions_version_and_event():
    user = accounts.create_account("alice", PASSWORD)
    original_hash = _account_row(user["user_id"])["password_hash"]
    accounts.record_session("alice", "sid-1")
    accounts.record_session("alice", "sid-2")

    result = accounts.disable_account(user["user_id"], "  spam account  ")

    assert result["success"] is True
    assert result["changed"] is True
    view = result["account"]
    assert view["status"] == "disabled"
    assert view["disabled_reason"] == "spam account"
    assert view["disabled_at"] is not None
    assert view["active_session_count"] == 0
    assert view == _listed_account(user["user_id"])

    row = _account_row(user["user_id"])
    assert row["status"] == "disabled"
    assert row["disabled_reason"] == "spam account"
    assert row["disabled_at"] is not None
    assert row["password_version"] == 2
    assert row["active_sessions"] == []
    assert row["password_hash"] == original_hash
    assert datetime.fromisoformat(view["disabled_at"]) == row["disabled_at"].astimezone(
        timezone.utc
    )

    events = _events(user["user_id"])
    assert len(events) == 1
    assert events[0]["action"] == "disable"
    assert events[0]["username"] == "alice"
    assert events[0]["reason"] == "spam account"
    assert "password_hash" not in str(events[0])


def test_disable_account_is_idempotent_and_keeps_original_details():
    user = accounts.create_account("alice", PASSWORD)
    first = accounts.disable_account(user["user_id"], "first reason")
    before = _account_row(user["user_id"])
    event_count = len(_events(user["user_id"]))

    second = accounts.disable_account(user["user_id"], "second reason")

    assert second["success"] is True
    assert second["changed"] is False
    assert second["account"] == first["account"]
    assert second["account"] == _listed_account(user["user_id"])
    after = _account_row(user["user_id"])
    assert after["disabled_at"] == before["disabled_at"]
    assert after["disabled_reason"] == "first reason"
    assert after["password_version"] == before["password_version"]
    assert len(_events(user["user_id"])) == event_count == 1


def test_disable_account_reason_boundary_and_validation():
    user = accounts.create_account("alice", PASSWORD)
    too_long = "x" * 201
    for reason, field in ((too_long, "reason"), (123, "reason")):
        with pytest.raises(FluxCVException) as info:
            accounts.disable_account(user["user_id"], reason)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": field}
        assert _account_row(user["user_id"])["status"] == "active"
        assert _events(user["user_id"]) == []

    blank = accounts.disable_account(user["user_id"], "   ")
    assert blank["changed"] is True
    assert blank["account"]["disabled_reason"] is None
    assert _account_row(user["user_id"])["disabled_reason"] is None

    other = accounts.create_account("bob", PASSWORD)
    exact = "y" * 200
    result = accounts.disable_account(other["user_id"], f"  {exact}  ")
    assert result["changed"] is True
    assert result["account"]["disabled_reason"] == exact


def test_disable_account_missing_and_invalid_user_id():
    missing = "user_missing"
    with pytest.raises(AccountNotFound) as info:
        accounts.disable_account(missing)
    assert info.value.status_code == 404
    assert info.value.code == "ACCOUNT_NOT_FOUND"
    assert missing in info.value.message
    assert _events() == []

    for invalid in ("", "bad id", "a" * 65, "中文", None, 123):
        with pytest.raises(FluxCVException) as info:
            accounts.disable_account(invalid)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "user_id"}
    assert _events() == []


def test_enable_account_restores_active_without_restoring_sessions():
    user = accounts.create_account("alice", PASSWORD)
    original_hash = _account_row(user["user_id"])["password_hash"]
    accounts.record_session("alice", "sid-old")
    accounts.disable_account(user["user_id"], "hold")
    disabled_row = _account_row(user["user_id"])
    assert disabled_row["password_version"] == 2

    result = accounts.enable_account(user["user_id"], "appeal accepted")

    assert result["success"] is True
    assert result["changed"] is True
    view = result["account"]
    assert view["status"] == "active"
    assert view["disabled_at"] is None
    assert view["disabled_reason"] is None
    assert view["active_session_count"] == 0
    assert view == _listed_account(user["user_id"])

    row = _account_row(user["user_id"])
    assert row["status"] == "active"
    assert row["disabled_at"] is None
    assert row["disabled_reason"] is None
    assert row["password_version"] == 2
    assert row["active_sessions"] == []
    assert row["password_hash"] == original_hash

    events = _events(user["user_id"])
    assert [event["action"] for event in events] == ["disable", "enable"]
    assert events[1]["reason"] == "appeal accepted"


def test_enable_active_account_is_noop_and_missing_returns_404():
    user = accounts.create_account("alice", PASSWORD)
    before = _account_row(user["user_id"])

    result = accounts.enable_account(user["user_id"], "nothing to do")

    assert result["success"] is True
    assert result["changed"] is False
    assert result["account"] == _listed_account(user["user_id"])
    after = _account_row(user["user_id"])
    assert after["status"] == "active"
    assert after["password_version"] == before["password_version"]
    assert after["disabled_at"] is None
    assert _events(user["user_id"]) == []

    with pytest.raises(AccountNotFound) as info:
        accounts.enable_account("user_missing")
    assert info.value.status_code == 404
    assert info.value.code == "ACCOUNT_NOT_FOUND"


def test_revoke_account_sessions_keeps_password_and_bumps_version():
    user = accounts.create_account("alice", PASSWORD)
    original_hash = _account_row(user["user_id"])["password_hash"]
    accounts.record_session("alice", "sid-1")
    accounts.record_session("alice", "sid-2")

    result = accounts.revoke_account_sessions(user["user_id"], "lost laptop")

    assert result["success"] is True
    assert result["changed"] is True
    view = result["account"]
    assert view["status"] == "active"
    assert view["active_session_count"] == 0
    assert view == _listed_account(user["user_id"])

    row = _account_row(user["user_id"])
    assert row["status"] == "active"
    assert row["password_hash"] == original_hash
    assert row["password_version"] == 2
    assert row["active_sessions"] == []

    events = _events(user["user_id"])
    assert len(events) == 1
    assert events[0]["action"] == "revoke_sessions"
    assert events[0]["reason"] == "lost laptop"


def test_revoke_sessions_for_disabled_account_with_residual_session():
    user = accounts.create_account("alice", PASSWORD)
    accounts.record_session("alice", "sid-old")
    accounts.disable_account(user["user_id"], "hold")
    _set_account_row(user["user_id"], active_sessions=["sid-residual"])
    before = _account_row(user["user_id"])
    assert before["status"] == "disabled"
    assert before["active_sessions"] == ["sid-residual"]

    result = accounts.revoke_account_sessions(user["user_id"], "cleanup")

    assert result["success"] is True
    assert result["changed"] is True
    view = result["account"]
    assert view["status"] == "disabled"
    assert view["disabled_reason"] == "hold"
    assert view["active_session_count"] == 0
    assert view == _listed_account(user["user_id"])

    after = _account_row(user["user_id"])
    assert after["status"] == "disabled"
    assert after["disabled_reason"] == "hold"
    assert after["disabled_at"] == before["disabled_at"]
    assert after["active_sessions"] == []
    assert after["password_version"] == before["password_version"] + 1
    events = _events(user["user_id"])
    assert [event["action"] for event in events] == ["disable", "revoke_sessions"]
    assert events[-1]["reason"] == "cleanup"


def test_revoke_sessions_without_active_sessions_is_noop():
    user = accounts.create_account("alice", PASSWORD)
    before = _account_row(user["user_id"])
    result = accounts.revoke_account_sessions(user["user_id"], "none")
    assert result["success"] is True
    assert result["changed"] is False
    assert result["account"]["status"] == "active"
    assert result["account"] == _listed_account(user["user_id"])
    after = _account_row(user["user_id"])
    assert after["password_version"] == before["password_version"]
    assert after["active_sessions"] == []
    assert _events(user["user_id"]) == []

    accounts.disable_account(user["user_id"], "hold")
    disabled_before = _account_row(user["user_id"])
    event_count = len(_events(user["user_id"]))
    again = accounts.revoke_account_sessions(user["user_id"], "none")
    assert again["success"] is True
    assert again["changed"] is False
    assert again["account"]["status"] == "disabled"
    assert again["account"] == _listed_account(user["user_id"])
    disabled_after = _account_row(user["user_id"])
    assert disabled_after["password_version"] == disabled_before["password_version"]
    assert disabled_after["disabled_at"] == disabled_before["disabled_at"]
    assert disabled_after["disabled_reason"] == "hold"
    assert disabled_after["active_sessions"] == []
    assert len(_events(user["user_id"])) == event_count == 1


def test_revoke_sessions_missing_and_invalid_user_id():
    with pytest.raises(AccountNotFound) as info:
        accounts.revoke_account_sessions("user_missing")
    assert info.value.status_code == 404
    assert info.value.code == "ACCOUNT_NOT_FOUND"

    for invalid in ("", "bad id", "a" * 65, "中文"):
        with pytest.raises(FluxCVException) as info:
            accounts.revoke_account_sessions(invalid)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"


def test_delete_account_cleans_five_tables_and_keeps_events():
    user = accounts.create_account("Alice_Dev", PASSWORD)
    other = accounts.create_account("bob", PASSWORD)
    accounts.record_session("Alice_Dev", "sid-1")
    _seed_business_rows(user["user_id"], "alice")
    _seed_business_rows(other["user_id"], "bob")
    accounts.record_session("bob", "sid-bob")
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO account_events (user_id, username, action, reason) "
            "VALUES (%s, %s, 'enable', 'prior')",
            (user["user_id"], "Alice_Dev"),
        )

    result = accounts.delete_account(user["user_id"], "user request")

    assert result == {"success": True, "changed": True, "account": None}
    assert _account_row(user["user_id"]) is None
    assert _business_rows_for(user["user_id"]) == {
        "user_profiles": [],
        "point_libraries": [],
        "point_library_backups": [],
        "resume_snapshots": [],
        "credit_wallets": [],
        "credit_transactions": [],
    }

    other_row = _account_row(other["user_id"])
    assert other_row is not None
    assert other_row["status"] == "active"
    assert all(
        len(rows) == 1
        for rows in _business_rows_for(other["user_id"]).values()
    )
    assert _events(other["user_id"]) == []

    events = _events(user["user_id"])
    assert [event["action"] for event in events] == ["enable", "delete"]
    assert events[-1]["username"] == "Alice_Dev"
    assert events[-1]["reason"] == "user request"

    with pytest.raises(AccountNotFound) as info:
        accounts.delete_account(user["user_id"])
    assert info.value.status_code == 404
    assert info.value.code == "ACCOUNT_NOT_FOUND"
    assert len(_events(user["user_id"])) == 2


def test_delete_demo_account_is_refused_without_changing_data():
    user = accounts.create_account(
        "demo", PASSWORD, user_id=accounts.DEMO_USER_ID, is_demo=True
    )
    _seed_business_rows(user["user_id"], "demo")
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO account_events (user_id, username, action, reason) "
            "VALUES (%s, %s, 'enable', 'prior')",
            (user["user_id"], "demo"),
        )
    account_before = _account_row(user["user_id"])
    business_before = _business_rows_for(user["user_id"])
    events_before = _events(user["user_id"])

    with pytest.raises(DemoAccountProtected) as info:
        accounts.delete_account(user["user_id"], "cleanup")

    assert info.value.status_code == 409
    assert info.value.code == "DEMO_ACCOUNT_PROTECTED"
    assert _account_row(user["user_id"]) == account_before
    assert _business_rows_for(user["user_id"]) == business_before
    assert _events(user["user_id"]) == events_before


def test_delete_rolls_back_when_business_table_delete_fails(monkeypatch):
    user = accounts.create_account("alice", PASSWORD)
    _seed_business_rows(user["user_id"], "alice")
    _set_account_row(user["user_id"], active_sessions=["sid-1"])
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO account_events (user_id, username, action, reason) "
            "VALUES (%s, %s, 'enable', 'prior')",
            (user["user_id"], "alice"),
        )
    account_before = _account_row(user["user_id"])
    business_before = _business_rows_for(user["user_id"])
    events_before = _events(user["user_id"])

    original = accounts._delete_rows_for_table

    def failing_delete(connection, table, user_id):
        if table == "point_library_backups":
            raise RuntimeError("injected delete failure")
        return original(connection, table, user_id)

    monkeypatch.setattr(accounts, "_delete_rows_for_table", failing_delete)
    with pytest.raises(RuntimeError, match="injected delete failure"):
        accounts.delete_account(user["user_id"], "cleanup")

    assert _account_row(user["user_id"]) == account_before
    assert _business_rows_for(user["user_id"]) == business_before
    assert _events(user["user_id"]) == events_before


def test_delete_rolls_back_when_event_insert_fails(monkeypatch):
    user = accounts.create_account("alice", PASSWORD)
    _seed_business_rows(user["user_id"], "alice")
    account_before = _account_row(user["user_id"])
    business_before = _business_rows_for(user["user_id"])

    def failing_event(*args, **kwargs):
        raise RuntimeError("injected event failure")

    monkeypatch.setattr(accounts, "_insert_account_event", failing_event)
    with pytest.raises(RuntimeError, match="injected event failure"):
        accounts.delete_account(user["user_id"], "cleanup")

    assert _account_row(user["user_id"]) == account_before
    assert _business_rows_for(user["user_id"]) == business_before
    assert _events(user["user_id"]) == []


def test_delete_account_rejects_invalid_input_without_changes():
    user = accounts.create_account("alice", PASSWORD)
    _seed_business_rows(user["user_id"], "alice")
    row_before = _account_row(user["user_id"])
    business_before = _business_rows_for(user["user_id"])

    with pytest.raises(FluxCVException) as info:
        accounts.delete_account(user["user_id"], "x" * 201)
    assert info.value.status_code == 422
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.details == {"field": "reason"}

    for invalid in ("", "bad id", "a" * 65, "中文"):
        with pytest.raises(FluxCVException) as info:
            accounts.delete_account(invalid)
        assert info.value.status_code == 422
        assert info.value.code == "VALIDATION_ERROR"
        assert info.value.details == {"field": "user_id"}

    assert _account_row(user["user_id"]) == row_before
    assert _business_rows_for(user["user_id"]) == business_before
    assert _events(user["user_id"]) == []


# ---- admin governance API (task 2.2) --------------------------------------

ADMIN_ROUTES = (
    ("GET", f"{ADMIN}/accounts", None),
    ("GET", f"{ADMIN}/account-events", None),
    ("POST", f"{ADMIN}/accounts/disable", {"user_id": "user_x"}),
    ("POST", f"{ADMIN}/accounts/enable", {"user_id": "user_x"}),
    ("POST", f"{ADMIN}/accounts/revoke-sessions", {"user_id": "user_x"}),
    ("POST", f"{ADMIN}/accounts/delete", {"user_id": "user_x"}),
)


def test_admin_governance_routes_refuse_missing_wrong_and_session_credentials():
    raw_client = TestClient(app)
    registered = raw_client.post(
        "/api/auth/register", json={"username": "alice_dev", "password": PASSWORD}
    )
    assert registered.status_code == 201
    session_token = registered.json()["token"]

    for method, url, payload in ADMIN_ROUTES:
        kwargs = {"json": payload} if payload is not None else {}
        missing = raw_client.request(method, url, **kwargs)
        assert missing.status_code == 401, f"{method} {url}"
        assert missing.json()["code"] == "UNAUTHORIZED"
        wrong = raw_client.request(
            method, url, headers={"X-Admin-Token": "wrong-token"}, **kwargs
        )
        assert wrong.status_code == 401, f"{method} {url}"
        session = raw_client.request(
            method, url, headers={"Authorization": f"Bearer {session_token}"}, **kwargs
        )
        assert session.status_code == 401, f"{method} {url}"
        assert session.json()["code"] == "UNAUTHORIZED"

    for headers in ({}, {"X-Admin-Token": "wrong-token"}):
        malformed = raw_client.post(
            f"{ADMIN}/accounts/disable",
            content=b"{bad",
            headers={"Content-Type": "application/json", **headers},
        )
        assert malformed.status_code == 401
        assert malformed.json()["code"] == "UNAUTHORIZED"


def test_admin_governance_routes_return_503_when_admin_token_unset(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", None)
    raw_client = TestClient(app)
    for method, url, payload in ADMIN_ROUTES:
        kwargs = {"json": payload} if payload is not None else {}
        resp = raw_client.request(
            method, url, headers={"X-Admin-Token": ADMIN_TOKEN}, **kwargs
        )
        assert resp.status_code == 503, f"{method} {url}"
        assert resp.json()["code"] == "ADMIN_TOKEN_NOT_CONFIGURED"


def test_admin_accounts_api_returns_sorted_whitelisted_accounts(client):
    first = accounts.create_account("alice", PASSWORD, user_id="user_alpha")
    second = accounts.create_account("bob", PASSWORD, user_id="user_beta")
    third = accounts.create_account("carol", PASSWORD, user_id="user_gamma")
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    _set_account_row(first["user_id"], created_at=base)
    _set_account_row(second["user_id"], created_at=base + timedelta(days=2))
    _set_account_row(third["user_id"], created_at=base + timedelta(days=1))
    accounts.record_session("alice", "sid-a1")
    accounts.record_session("alice", "sid-a2")
    disabled = accounts.disable_account(second["user_id"], "policy violation")

    resp = client.get(f"{ADMIN}/accounts")

    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"accounts", "total"}
    assert body["total"] == 3
    assert [item["user_id"] for item in body["accounts"]] == [
        "user_beta",
        "user_gamma",
        "user_alpha",
    ]
    assert body["accounts"] == accounts.list_accounts()
    beta = body["accounts"][0]
    assert beta == disabled["account"]
    assert beta["status"] == "disabled"
    assert beta["disabled_reason"] == "policy violation"
    assert beta["active_session_count"] == 0
    alpha = body["accounts"][2]
    assert alpha["status"] == "active"
    assert alpha["active_session_count"] == 2
    assert "password_hash" not in resp.text
    assert "password_version" not in resp.text
    assert "active_sessions" not in resp.text
    assert "sid-a1" not in resp.text and "sid-a2" not in resp.text
    assert ADMIN_TOKEN not in resp.text
    assert _account_row(second["user_id"])["password_hash"] not in resp.text


def test_admin_account_events_api_orders_limits_and_validates_limit(client):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO account_events "
            "(user_id, username, action, reason, created_at) VALUES "
            "('user_tie', 'Tie', 'enable', 'first', '2026-01-01T00:00:00+00:00'), "
            "('user_tie', 'Tie', 'disable', 'second', '2026-01-01T00:00:00+00:00'), "
            "('user_late', 'Late', 'delete', NULL, '2026-01-02T00:00:00+00:00')"
        )

    resp = client.get(f"{ADMIN}/account-events")

    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"events", "count"}
    assert body["count"] == 3
    assert [event["reason"] for event in body["events"]] == [None, "second", "first"]
    assert all(
        set(event) == {"id", "user_id", "username", "action", "reason", "created_at"}
        for event in body["events"]
    )
    assert "password" not in resp.text.lower()
    assert datetime.fromisoformat(body["events"][0]["created_at"]).tzinfo is not None

    limited = client.get(f"{ADMIN}/account-events", params={"limit": 2})
    assert limited.status_code == 200
    assert limited.json()["count"] == 2
    assert [event["reason"] for event in limited.json()["events"]] == [None, "second"]

    for invalid in (0, 201, -1, "abc"):
        bad = client.get(f"{ADMIN}/account-events", params={"limit": invalid})
        assert bad.status_code == 422


def test_admin_account_action_endpoints_match_list_and_are_idempotent(client):
    user = accounts.create_account("alice", PASSWORD)
    accounts.record_session("alice", "sid-1")

    disabled = client.post(
        f"{ADMIN}/accounts/disable",
        json={"user_id": user["user_id"], "reason": "  spam account  "},
    )
    assert disabled.status_code == 200
    disabled_body = disabled.json()
    assert set(disabled_body) == {"success", "changed", "account"}
    assert disabled_body["success"] is True
    assert disabled_body["changed"] is True
    view = disabled_body["account"]
    assert view["status"] == "disabled"
    assert view["disabled_reason"] == "spam account"
    assert view["disabled_at"] is not None
    assert view["active_session_count"] == 0
    listed = client.get(f"{ADMIN}/accounts").json()
    assert listed["accounts"] == [view]

    repeated_disable = client.post(
        f"{ADMIN}/accounts/disable", json={"user_id": user["user_id"]}
    )
    assert repeated_disable.status_code == 200
    assert repeated_disable.json() == {
        "success": True,
        "changed": False,
        "account": view,
    }

    enabled = client.post(
        f"{ADMIN}/accounts/enable",
        json={"user_id": user["user_id"], "reason": "appeal accepted"},
    )
    assert enabled.status_code == 200
    enabled_body = enabled.json()
    assert enabled_body["changed"] is True
    enabled_view = enabled_body["account"]
    assert enabled_view["status"] == "active"
    assert enabled_view["disabled_at"] is None
    assert enabled_view["disabled_reason"] is None
    assert enabled_view["active_session_count"] == 0
    assert client.get(f"{ADMIN}/accounts").json()["accounts"] == [enabled_view]

    repeated_enable = client.post(
        f"{ADMIN}/accounts/enable", json={"user_id": user["user_id"]}
    )
    assert repeated_enable.json() == {
        "success": True,
        "changed": False,
        "account": enabled_view,
    }

    accounts.record_session("alice", "sid-2")
    revoked = client.post(
        f"{ADMIN}/accounts/revoke-sessions",
        json={"user_id": user["user_id"], "reason": "lost laptop"},
    )
    assert revoked.status_code == 200
    revoked_body = revoked.json()
    assert revoked_body["changed"] is True
    revoked_view = revoked_body["account"]
    assert revoked_view["status"] == "active"
    assert revoked_view["active_session_count"] == 0
    assert client.get(f"{ADMIN}/accounts").json()["accounts"] == [revoked_view]

    repeated_revoke = client.post(
        f"{ADMIN}/accounts/revoke-sessions", json={"user_id": user["user_id"]}
    )
    assert repeated_revoke.json() == {
        "success": True,
        "changed": False,
        "account": revoked_view,
    }

    events = client.get(f"{ADMIN}/account-events").json()
    assert events["count"] == len(_events()) == 3
    assert [event["action"] for event in events["events"]] == [
        "revoke_sessions",
        "enable",
        "disable",
    ]
    assert events["events"][2]["reason"] == "spam account"


def test_admin_account_action_errors_404_409_422(client):
    user = accounts.create_account("alice", PASSWORD)
    accounts.create_account(
        "demo", PASSWORD, user_id=accounts.DEMO_USER_ID, is_demo=True
    )

    for action in ("disable", "enable", "revoke-sessions", "delete"):
        missing = client.post(
            f"{ADMIN}/accounts/{action}", json={"user_id": "user_missing"}
        )
        assert missing.status_code == 404, action
        missing_body = missing.json()
        assert missing_body["code"] == "ACCOUNT_NOT_FOUND"
        assert "user_missing" in missing_body["message"]

    protected = client.post(
        f"{ADMIN}/accounts/delete", json={"user_id": accounts.DEMO_USER_ID}
    )
    assert protected.status_code == 409
    assert protected.json()["code"] == "DEMO_ACCOUNT_PROTECTED"
    assert _account_row(accounts.DEMO_USER_ID)["status"] == "active"
    assert _account_row(accounts.DEMO_USER_ID)["is_demo"] is True

    bad_id = client.post(
        f"{ADMIN}/accounts/disable", json={"user_id": "bad id"}
    )
    assert bad_id.status_code == 422
    assert bad_id.json()["code"] == "VALIDATION_ERROR"
    assert bad_id.json()["details"] == {"field": "user_id"}

    long_reason = client.post(
        f"{ADMIN}/accounts/disable",
        json={"user_id": user["user_id"], "reason": "x" * 201},
    )
    assert long_reason.status_code == 422
    assert long_reason.json()["code"] == "VALIDATION_ERROR"
    assert long_reason.json()["details"] == {"field": "reason"}

    for payload in ({}, {"user_id": 123}, {"user_id": user["user_id"], "reason": 123}):
        pydantic_error = client.post(f"{ADMIN}/accounts/disable", json=payload)
        assert pydantic_error.status_code == 422
        assert "detail" in pydantic_error.json()

    assert _account_row(user["user_id"])["status"] == "active"
    assert _events() == []


def test_admin_delete_api_cleans_business_rows_frees_username_and_rejects_old_jwt(client):
    raw_client = TestClient(app)
    registered = raw_client.post(
        "/api/auth/register", json={"username": "Alice_Dev", "password": PASSWORD}
    )
    assert registered.status_code == 201
    user_id = registered.json()["user_id"]
    token = registered.json()["token"]
    _seed_business_rows(user_id, "alice")

    deleted = client.post(
        f"{ADMIN}/accounts/delete",
        json={"user_id": user_id, "reason": "user request"},
    )

    assert deleted.status_code == 200
    assert deleted.json() == {"success": True, "changed": True, "account": None}
    assert _account_row(user_id) is None
    assert _business_rows_for(user_id) == {
        "user_profiles": [],
        "point_libraries": [],
        "point_library_backups": [],
        "resume_snapshots": [],
        "credit_wallets": [],
        "credit_transactions": [],
    }
    assert client.get(f"{ADMIN}/accounts").json() == {"accounts": [], "total": 0}
    events = client.get(f"{ADMIN}/account-events").json()
    assert events["count"] == 1
    assert events["events"][0]["action"] == "delete"
    assert events["events"][0]["username"] == "Alice_Dev"
    assert events["events"][0]["reason"] == "user request"

    old_session = raw_client.get(
        f"/api/points/{user_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert old_session.status_code == 401
    assert old_session.json()["code"] == "UNAUTHORIZED"

    again = raw_client.post(
        "/api/auth/register", json={"username": "alice_dev", "password": PASSWORD}
    )
    assert again.status_code == 201
    assert again.json()["user_id"] != user_id


def test_existing_profiles_ops_endpoint_unchanged(client):
    user = accounts.create_account("alice", PASSWORD)
    _seed_business_rows(user["user_id"], "alice")

    resp = client.get("/api/profiles")

    assert resp.status_code == 200
    assert resp.json() == {"users": [{"user_id": user["user_id"]}]}


def test_delete_rolls_back_when_credit_table_delete_fails(monkeypatch):
    user = accounts.create_account("alice", PASSWORD)
    _seed_business_rows(user["user_id"], "alice")
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO account_events (user_id, username, action, reason) "
            "VALUES (%s, %s, 'enable', 'prior')",
            (user["user_id"], "alice"),
        )
    account_before = _account_row(user["user_id"])
    business_before = _business_rows_for(user["user_id"])
    events_before = _events(user["user_id"])

    original = accounts._delete_rows_for_table

    def failing_delete(connection, table, user_id):
        if table == "credit_transactions":
            raise RuntimeError("injected credit delete failure")
        return original(connection, table, user_id)

    monkeypatch.setattr(accounts, "_delete_rows_for_table", failing_delete)
    with pytest.raises(RuntimeError, match="injected credit delete failure"):
        accounts.delete_account(user["user_id"], "cleanup")

    assert _account_row(user["user_id"]) == account_before
    assert _business_rows_for(user["user_id"]) == business_before
    assert _events(user["user_id"]) == events_before
