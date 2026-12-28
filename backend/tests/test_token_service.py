"""Tests for the JWT session token service (change user-auth).

Scenarios from .viberigor/changes/user-auth/specs/user-auth/spec.md,
Requirement: 登录会话的构成与校验（含登出/改密对会话的影响）.
"""

import time

import jwt as pyjwt
import pytest

from app.config import settings
from app.db.connection import get_connection
from app.exceptions import AuthNotConfigured, FluxCVException
from app.services import accounts, tokens

SECRET = "test-secret-for-token-service-0123456789"

SEVEN_DAYS = 7 * 24 * 3600


@pytest.fixture(autouse=True)
def _jwt_secret(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", SECRET)


def _account(username="alice", password="super-secret-1"):
    return accounts.create_account(username, password)


def _craft(payload_overrides=None, key=SECRET):
    """Craft a token outside issue_token to isolate single failure causes."""
    payload = {
        "sub": "user_x",
        "ver": 1,
        "sid": "crafted-sid",
        "exp": int(time.time()) + 3600,
    }
    payload.update(payload_overrides or {})
    return pyjwt.encode(payload, key, algorithm="HS256")


def test_issue_token_payload_and_active_session():
    account = _account()
    before = time.time()

    token = tokens.issue_token(account)

    payload = pyjwt.decode(token, SECRET, algorithms=["HS256"])
    assert set(payload.keys()) == {"sub", "ver", "sid", "exp"}
    assert payload["sub"] == account["user_id"]
    assert payload["ver"] == 1
    assert before + SEVEN_DAYS - 5 <= payload["exp"] <= time.time() + SEVEN_DAYS + 5
    stored = accounts.find_account_by_username("alice")
    assert payload["sid"] in stored["active_sessions"]


def test_verify_token_returns_session_identity():
    account = _account()
    token = tokens.issue_token(account)

    identity = tokens.verify_token(token)

    assert identity["user_id"] == account["user_id"]
    assert identity["username"] == "alice"
    assert identity["username_lower"] == "alice"
    assert identity["sid"]


def test_expired_token_rejected_with_401():
    account = _account()
    accounts.record_session("alice", "crafted-sid")
    token = _craft({"sub": account["user_id"], "exp": int(time.time()) - 10})

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "UNAUTHORIZED"


def test_stale_password_version_rejected_with_401():
    account = _account()
    token = tokens.issue_token(account)

    accounts.set_password("alice", "new-secret-22")

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "UNAUTHORIZED"


def test_wrong_signature_rejected_with_401():
    account = _account()
    accounts.record_session("alice", "crafted-sid")
    token = _craft({"sub": account["user_id"]}, key="other-secret-for-signature-0123456789")

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)

    assert exc_info.value.status_code == 401


def test_sid_not_active_rejected_with_401():
    account = _account()
    token = tokens.issue_token(account)
    payload = pyjwt.decode(token, SECRET, algorithms=["HS256"])

    accounts.remove_session("alice", payload["sid"])

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)

    assert exc_info.value.status_code == 401


def test_unknown_user_token_rejected_with_401():
    token = _craft({"sub": "user_nobody"})

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)

    assert exc_info.value.status_code == 401


@pytest.mark.parametrize("bad_token", [None, "", "not-a-jwt"])
def test_malformed_token_rejected_with_401(bad_token):
    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(bad_token)

    assert exc_info.value.status_code == 401


def test_missing_secret_rejects_issue_and_verify_with_503(monkeypatch):
    token = _craft()
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", "")

    with pytest.raises(AuthNotConfigured) as exc_info:
        tokens.issue_token(_account())
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "AUTH_NOT_CONFIGURED"

    with pytest.raises(AuthNotConfigured):
        tokens.verify_token(token)


def test_whitespace_secret_counts_as_unconfigured(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", "   ")

    with pytest.raises(AuthNotConfigured):
        tokens.issue_token(_account())


def test_revoke_session_invalidates_token():
    account = _account()
    token = tokens.issue_token(account)

    tokens.revoke_session(token)

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)
    assert exc_info.value.status_code == 401
    assert accounts.find_account_by_username("alice")["active_sessions"] == []


def test_change_password_invalidates_issued_token():
    account = _account()
    old_token = tokens.issue_token(account)

    accounts.set_password("alice", "new-secret-22")

    with pytest.raises(FluxCVException):
        tokens.verify_token(old_token)

    fresh = tokens.issue_token(accounts.find_account_by_username("alice"))
    payload = pyjwt.decode(fresh, SECRET, algorithms=["HS256"])
    assert payload["ver"] == 2


def test_disabled_status_rejects_token_even_when_version_and_sid_match():
    account = _account()
    token = tokens.issue_token(account)
    with get_connection() as connection:
        connection.execute(
            "UPDATE accounts SET status = 'disabled' WHERE user_id = %s",
            (account["user_id"],),
        )

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "UNAUTHORIZED"


def test_governance_disable_and_enable_keep_old_token_invalid_until_new_login():
    account = _account()
    old_token = tokens.issue_token(account)

    accounts.disable_account(account["user_id"], "hold")
    with pytest.raises(FluxCVException) as disabled_info:
        tokens.verify_token(old_token)
    assert disabled_info.value.status_code == 401

    accounts.enable_account(account["user_id"], "appeal accepted")
    with pytest.raises(FluxCVException) as enable_info:
        tokens.verify_token(old_token)
    assert enable_info.value.status_code == 401

    refreshed = accounts.find_account_by_username("alice")
    assert refreshed["status"] == "active"
    assert refreshed["password_version"] == 2
    fresh_token = tokens.issue_token(refreshed)
    identity = tokens.verify_token(fresh_token)
    assert identity["user_id"] == account["user_id"]


def test_deleted_account_token_is_rejected_with_401():
    account = _account()
    token = tokens.issue_token(account)

    accounts.delete_account(account["user_id"], "user request")

    with pytest.raises(FluxCVException) as exc_info:
        tokens.verify_token(token)
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "UNAUTHORIZED"
