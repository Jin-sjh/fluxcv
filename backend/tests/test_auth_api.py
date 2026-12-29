"""API tests for the auth routes (change user-auth).

Scenarios from .viberigor/changes/user-auth/specs/user-auth/spec.md:
register / login / logout / change-password, uniform error codes and
credential-free responses and logs.

Note: the session gateway does not exist yet (task 1.5), so after logout the
revoked token is checked through the token service directly; the full
business-endpoint path is covered by tests/test_session_gate.py.
"""

import logging

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.connection import get_connection
from app.exceptions import FluxCVException
from app.main import app
from app.services import accounts, tokens
from db_helpers import account_rows, credit_transaction_rows, wallet_rows

SECRET = "test-secret-for-auth-api-0123456789"

PASSWORD = "super-secret-1"
WRONG_PASSWORD = "wrong-password-1"
NEW_PASSWORD = "brand-new-secret-2"

AUTH = "/api/auth"


@pytest.fixture(autouse=True)
def _jwt_secret(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", SECRET)


def _register(client, username="alice_dev", password=PASSWORD):
    return client.post(f"{AUTH}/register", json={"username": username, "password": password})


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_returns_session_and_stores_account(client):
    response = _register(client, username="Alice_Dev")

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "Alice_Dev"
    assert body["user_id"].startswith("user_")
    assert isinstance(body["token"], str) and body["token"]

    stored = accounts.find_account_by_username("alice_dev")
    assert stored["user_id"] == body["user_id"]
    rows = account_rows()
    assert len(rows) == 1
    assert rows[0]["username_lower"] == "alice_dev"
    assert rows[0]["username"] == "Alice_Dev"
    assert rows[0]["user_id"] == body["user_id"]
    assert rows[0]["password_hash"].startswith("$2")
    assert rows[0]["password_version"] == 1
    payload = pyjwt.decode(body["token"], SECRET, algorithms=["HS256"])
    assert payload["sub"] == body["user_id"]
    assert payload["sid"] in rows[0]["active_sessions"]


def test_register_does_not_open_wallet_until_first_credit_use(client):
    response = _register(client, username="credit_register")
    assert response.status_code == 201
    body = response.json()
    uid = body["user_id"]
    assert wallet_rows() == []
    assert credit_transaction_rows(uid) == []

    session = TestClient(
        app, headers={"Authorization": f"Bearer {body['token']}"}
    )
    balance = session.get("/api/credits/balance")
    assert balance.status_code == 200, balance.text
    assert balance.json() == {"balance": 100, "exempt": False}
    assert [(row["user_id"], row["balance"]) for row in wallet_rows()] == [
        (uid, 100)
    ]
    rows = credit_transaction_rows(uid)
    assert [
        (row["action"], row["delta"], row["balance_after"]) for row in rows
    ] == [("signup", 100, 100)]
    again = session.get("/api/credits/balance")
    assert again.status_code == 200
    assert again.json() == {"balance": 100, "exempt": False}
    assert len(credit_transaction_rows(uid)) == 1


def test_login_after_register_with_case_variant(client):
    _register(client, username="Alice_Dev")

    response = client.post(f"{AUTH}/login", json={"username": "aLICE_dEV", "password": PASSWORD})

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "Alice_Dev"
    assert body["token"]


def test_register_response_never_contains_credentials(client):
    response = _register(client)

    body_text = response.text
    assert PASSWORD not in body_text
    assert "$2b$" not in body_text


def test_register_duplicate_case_folded_conflict(client):
    first = _register(client, username="Alice")
    duplicate = _register(client, username="alice")

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "USERNAME_TAKEN"
    assert accounts.find_account_by_username("alice")["user_id"] == first.json()["user_id"]


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("a", PASSWORD),  # too short
        ("ab-cd", PASSWORD),  # bad character
        ("ok_name", "short"),  # password too short
        ("ok_name", "x" * 73),  # password beyond 72 bytes
    ],
)
def test_register_invalid_credentials_rejected_with_422(client, username, password):
    response = _register(client, username=username, password=password)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert accounts.find_account_by_username(username) is None


def test_register_without_secret_is_503_and_creates_no_account(monkeypatch, client):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", "")

    response = _register(client)

    assert response.status_code == 503
    assert response.json()["code"] == "AUTH_NOT_CONFIGURED"
    assert accounts.find_account_by_username("alice_dev") is None


def test_login_success_returns_session(client):
    registered = _register(client).json()

    response = client.post(f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD})

    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == registered["user_id"]
    assert body["token"]

    payload = pyjwt.decode(body["token"], SECRET, algorithms=["HS256"])
    stored = accounts.find_account_by_username("alice_dev")
    assert payload["sid"] in stored["active_sessions"]


@pytest.mark.parametrize("username", ["ghost_user", "alice_dev"])
def test_login_failures_are_uniform_401(client, username):
    if username == "alice_dev":
        _register(client)

    response = client.post(f"{AUTH}/login", json={"username": username, "password": WRONG_PASSWORD})

    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "INVALID_CREDENTIALS"
    assert body["message"] == "用户名或密码不正确"


def test_login_after_account_row_deleted_is_401(client):
    _register(client)
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM accounts WHERE username_lower = %s", ("alice_dev",)
        )
    assert account_rows() == []

    response = client.post(
        f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
    )

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_login_without_secret_is_503(monkeypatch, client):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", "")

    response = client.post(f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD})

    assert response.status_code == 503
    assert response.json()["code"] == "AUTH_NOT_CONFIGURED"


def test_login_disabled_demo_account_is_rejected(client):
    accounts.create_account("demo_user", PASSWORD, is_demo=True)

    response = client.post(f"{AUTH}/login", json={"username": "demo_user", "password": PASSWORD})

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_login_governance_disabled_account_with_correct_password_is_uniform_401(client):
    registered = _register(client).json()
    accounts.disable_account(registered["user_id"], "policy violation")
    before = accounts.find_account_by_username("alice_dev")

    response = client.post(
        f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
    )

    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "INVALID_CREDENTIALS"
    assert body["message"] == "用户名或密码不正确"
    assert "token" not in body
    after = accounts.find_account_by_username("alice_dev")
    assert after["active_sessions"] == []
    assert after["password_version"] == before["password_version"]


def test_register_same_username_while_disabled_is_409(client):
    first = _register(client).json()
    accounts.disable_account(first["user_id"], "hold")

    response = _register(client, username="ALICE_DEV", password="another-secret-2")

    assert response.status_code == 409
    assert response.json()["code"] == "USERNAME_TAKEN"
    assert accounts.find_account_by_username("alice_dev")["user_id"] == first["user_id"]


def test_disabled_login_failures_trigger_lockout(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_MAX_FAILURES", 3)
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS", 900)
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_LOCKOUT_SECONDS", 900)
    registered = _register(client).json()
    accounts.disable_account(registered["user_id"], "hold")

    for _ in range(3):
        response = client.post(
            f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
        )
        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"

    locked = client.post(
        f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
    )
    assert locked.status_code == 429
    assert locked.json()["code"] == "RATE_LIMITED"
    assert locked.headers.get("Retry-After")
    assert "token" not in locked.json()
    assert accounts.find_account_by_username("alice_dev")["active_sessions"] == []


def test_disabled_login_failures_reset_after_enable_and_success(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_MAX_FAILURES", 3)
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS", 900)
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_LOCKOUT_SECONDS", 900)
    registered = _register(client).json()
    accounts.disable_account(registered["user_id"], "hold")
    for _ in range(2):
        assert (
            client.post(
                f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
            ).status_code
            == 401
        )

    accounts.enable_account(registered["user_id"], "appeal accepted")
    ok = client.post(
        f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
    )
    assert ok.status_code == 200
    assert ok.json()["token"]

    # A successful login reset the counter: two more failures still do not lock.
    for _ in range(2):
        assert (
            client.post(
                f"{AUTH}/login", json={"username": "alice_dev", "password": WRONG_PASSWORD}
            ).status_code
            == 401
        )
    again = client.post(
        f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD}
    )
    assert again.status_code == 200


def test_logout_requires_session_and_revokes_token(client):
    token = _register(client).json()["token"]

    missing = client.post(f"{AUTH}/logout")
    garbage = client.post(f"{AUTH}/logout", headers=_bearer("not-a-jwt"))
    ok = client.post(f"{AUTH}/logout", headers=_bearer(token))

    assert missing.status_code == 401
    assert garbage.status_code == 401
    assert ok.status_code == 200
    assert ok.json() == {"success": True}
    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)
    assert exc_info.value.status_code == 401


def test_change_password_wrong_old_password_rejects_and_keeps_data(client):
    token = _register(client).json()["token"]

    response = client.post(
        f"{AUTH}/change-password",
        json={"old_password": WRONG_PASSWORD, "new_password": NEW_PASSWORD},
        headers=_bearer(token),
    )

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "INVALID_CREDENTIALS"
    assert body["message"] == "原密码不正确"
    stored = accounts.find_account_by_username("alice_dev")
    assert stored["password_version"] == 1
    assert stored["active_sessions"]  # untouched
    tokens.verify_token(token)  # session still valid


def test_change_password_success_revokes_all_sessions(client):
    token = _register(client).json()["token"]

    response = client.post(
        f"{AUTH}/change-password",
        json={"old_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=_bearer(token),
    )

    assert response.status_code == 200
    assert response.json() == {"success": True}
    stored = accounts.find_account_by_username("alice_dev")
    assert stored["password_version"] == 2
    with pytest.raises(FluxCVException):
        tokens.verify_token(token)
    old_login = client.post(f"{AUTH}/login", json={"username": "alice_dev", "password": PASSWORD})
    assert old_login.status_code == 401
    new_login = client.post(f"{AUTH}/login", json={"username": "alice_dev", "password": NEW_PASSWORD})
    assert new_login.status_code == 200


def test_change_password_invalid_new_password_is_422(client):
    token = _register(client).json()["token"]

    response = client.post(
        f"{AUTH}/change-password",
        json={"old_password": PASSWORD, "new_password": "short"},
        headers=_bearer(token),
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    stored = accounts.find_account_by_username("alice_dev")
    assert stored["password_version"] == 1
    tokens.verify_token(token)


def test_change_password_requires_session(client):
    missing = client.post(
        f"{AUTH}/change-password",
        json={"old_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    garbage = client.post(
        f"{AUTH}/change-password",
        json={"old_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=_bearer("not-a-jwt"),
    )

    assert missing.status_code == 401
    assert garbage.status_code == 401


def test_auth_logs_never_contain_credentials(client, caplog):
    with caplog.at_level(logging.INFO):
        _register(client)
        client.post(f"{AUTH}/login", json={"username": "alice_dev", "password": WRONG_PASSWORD})
        client.post(
            f"{AUTH}/change-password",
            json={"old_password": WRONG_PASSWORD, "new_password": NEW_PASSWORD},
            headers=_bearer("not-a-jwt"),
        )
        client.post(f"{AUTH}/login", json={"username": "ghost_user", "password": WRONG_PASSWORD})

    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert PASSWORD not in logged
    assert WRONG_PASSWORD not in logged
    assert NEW_PASSWORD not in logged
    assert "$2b$" not in logged
    assert SECRET not in logged
