"""API tests for auth rate limiting (change prod-foundation).

Covers login failure lockout per IP + username, register attempt limits per IP,
the 429 contract (RATE_LIMITED, Retry-After, details.retry_after), isolation
between keys, reset on success, and credential-free responses/logs.
"""

import logging
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import accounts

PASSWORD = "super-secret-1"
WRONG_PASSWORD = "wrong-password-1"
AUTH = "/api/auth"


@pytest.fixture
def names():
    suffix = uuid.uuid4().hex[:10]
    return {
        "alice": f"alice_{suffix}",
        "bob": f"bob_{suffix}",
        "nobody": f"nobody_{suffix}",
        "other": f"other_{suffix}",
    }


def _client(ip: str = "10.0.0.1"):
    return TestClient(app, client=(ip, 50000), headers={"X-Admin-Token": "test-admin-token-fixture"})


@pytest.fixture(autouse=True)
def _thresholds(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_MAX_FAILURES", 3)
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS", 900)
    monkeypatch.setattr(settings, "FLUXCV_LOGIN_LOCKOUT_SECONDS", 900)
    monkeypatch.setattr(settings, "FLUXCV_REGISTER_MAX_ATTEMPTS", 3)
    monkeypatch.setattr(settings, "FLUXCV_REGISTER_WINDOW_SECONDS", 600)


def _register(ip: str, username: str, password: str = PASSWORD):
    return _client(ip).post(f"{AUTH}/register", json={"username": username, "password": password})


def _login(ip: str, username: str, password: str):
    return _client(ip).post(f"{AUTH}/login", json={"username": username, "password": password})


def _assert_rate_limited(response):
    assert response.status_code == 429
    body = response.json()
    assert body["status"] == "error"
    assert body["code"] == "RATE_LIMITED"
    assert body["message"] == "尝试过于频繁，请稍后再试"
    assert isinstance(body["details"]["retry_after"], int)
    assert body["details"]["retry_after"] > 0
    retry_after = response.headers.get("Retry-After")
    assert retry_after is not None and retry_after.isdigit() and int(retry_after) > 0
    assert body["details"]["retry_after"] == int(retry_after)


def test_login_locks_after_threshold_with_existing_account(names):
    alice = names["alice"]
    assert _register("10.0.0.2", alice).status_code == 201

    for _ in range(3):
        response = _login("10.0.0.1", alice, WRONG_PASSWORD)
        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"

    locked = _login("10.0.0.1", alice, WRONG_PASSWORD)
    _assert_rate_limited(locked)
    assert PASSWORD not in locked.text
    assert WRONG_PASSWORD not in locked.text


def test_login_lockout_does_not_leak_account_existence(names):
    alice, nobody = names["alice"], names["nobody"]
    assert _register("10.0.0.2", alice).status_code == 201

    existing_errors = []
    missing_errors = []
    for _ in range(3):
        existing_errors.append(_login("10.0.0.10", alice, WRONG_PASSWORD).json())
        missing_errors.append(_login("10.0.0.11", nobody, WRONG_PASSWORD).json())
    assert existing_errors == missing_errors
    assert all(item["code"] == "INVALID_CREDENTIALS" for item in existing_errors)

    existing_lock = _login("10.0.0.10", alice, WRONG_PASSWORD)
    missing_lock = _login("10.0.0.11", nobody, WRONG_PASSWORD)
    assert existing_lock.status_code == missing_lock.status_code == 429
    assert existing_lock.json() == missing_lock.json()
    assert existing_lock.headers["Retry-After"] == missing_lock.headers["Retry-After"]


def test_lockout_rejects_correct_password_and_issues_no_session(names):
    alice = names["alice"]
    assert _register("10.0.0.2", alice).status_code == 201
    for _ in range(3):
        _login("10.0.0.1", alice, WRONG_PASSWORD)

    locked = _login("10.0.0.1", alice, PASSWORD)
    _assert_rate_limited(locked)
    assert "token" not in locked.json()
    assert locked.headers.get("authorization") is None

    # The lock state is not extended or reset by the rejected attempt.
    again = _login("10.0.0.1", alice, PASSWORD)
    _assert_rate_limited(again)
    assert int(again.headers["Retry-After"]) <= int(locked.headers["Retry-After"])


def test_lockout_is_scoped_to_ip_and_username(names):
    alice, bob = names["alice"], names["bob"]
    assert _register("10.0.0.2", alice).status_code == 201
    assert _register("10.0.0.2", bob).status_code == 201
    for _ in range(3):
        _login("10.0.0.1", alice, WRONG_PASSWORD)
    _assert_rate_limited(_login("10.0.0.1", alice, WRONG_PASSWORD))

    other_ip = _login("10.0.0.3", alice, PASSWORD)
    assert other_ip.status_code == 200
    assert other_ip.json()["token"]

    other_user = _login("10.0.0.1", bob, PASSWORD)
    assert other_user.status_code == 200
    assert other_user.json()["token"]

    case_variant = _login("10.0.0.3", alice.upper(), PASSWORD)
    assert case_variant.status_code == 200


def test_successful_login_resets_failure_count(names):
    alice = names["alice"]
    assert _register("10.0.0.2", alice).status_code == 201
    for _ in range(2):
        assert _login("10.0.0.1", alice, WRONG_PASSWORD).status_code == 401
    assert _login("10.0.0.1", alice, PASSWORD).status_code == 200

    assert _login("10.0.0.1", alice, WRONG_PASSWORD).status_code == 401
    assert _login("10.0.0.1", alice, WRONG_PASSWORD).status_code == 401
    # Would be locked here if the earlier failures had not been reset.
    assert _login("10.0.0.1", alice, PASSWORD).status_code == 200


def test_lockout_response_and_logs_never_contain_credentials(names, caplog):
    alice = names["alice"]
    assert _register("10.0.0.2", alice).status_code == 201
    with caplog.at_level(logging.DEBUG):
        for _ in range(3):
            _login("10.0.0.1", alice, WRONG_PASSWORD)
        locked = _login("10.0.0.1", alice, PASSWORD)
        _assert_rate_limited(locked)

    logs = "\n".join(record.getMessage() for record in caplog.records)
    assert PASSWORD not in logs
    assert WRONG_PASSWORD not in logs
    assert "test-jwt-secret" not in logs
    assert "$2b$" not in logs
    assert alice.lower() not in logs


def test_register_is_limited_per_ip(names):
    suffix = uuid.uuid4().hex[:10]
    for index in range(3):
        response = _register("10.0.0.5", f"reg_{suffix}_{index}")
        assert response.status_code == 201

    limited = _register("10.0.0.5", names["other"])
    _assert_rate_limited(limited)
    assert "token" not in limited.json()
    assert accounts.find_account_by_username(names["other"]) is None

    other_ip = _register("10.0.0.6", names["other"])
    assert other_ip.status_code == 201
    assert other_ip.json()["token"]


def test_register_limit_counts_failed_attempts(names):
    alice = names["alice"]
    assert _register("10.0.0.7", alice).status_code == 201
    for _ in range(2):
        assert _register("10.0.0.7", alice).status_code == 409

    _assert_rate_limited(_register("10.0.0.7", names["other"]))
    assert accounts.find_account_by_username(names["other"]) is None


def test_rate_limit_defaults_are_configurable():
    for name in (
        "FLUXCV_LOGIN_MAX_FAILURES",
        "FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS",
        "FLUXCV_LOGIN_LOCKOUT_SECONDS",
        "FLUXCV_REGISTER_MAX_ATTEMPTS",
        "FLUXCV_REGISTER_WINDOW_SECONDS",
    ):
        field = type(settings).model_fields[name]
        assert (field.alias or name) == name
        assert field.default is not None


def test_structured_login_key_isolates_ipv6_shapes(names):
    # Old string concatenation mapped both pairs to "2001:db8::1:2:x".
    first_ip, first_user = "2001:db8::1", "2:x"
    second_ip, second_user = "2001:db8::1:2", "x"
    for _ in range(3):
        assert _client(first_ip).post(
            f"{AUTH}/login", json={"username": first_user, "password": WRONG_PASSWORD}
        ).status_code == 401
    _assert_rate_limited(
        _client(first_ip).post(
            f"{AUTH}/login", json={"username": first_user, "password": WRONG_PASSWORD}
        )
    )
    other = _client(second_ip).post(
        f"{AUTH}/login", json={"username": second_user, "password": WRONG_PASSWORD}
    )
    assert other.status_code == 401


def test_login_failures_with_padded_username_do_not_lock_real_account(names):
    alice = names["alice"]
    assert _register("10.0.0.2", alice).status_code == 201
    for _ in range(3):
        assert _login("10.0.0.1", f" {alice} ", WRONG_PASSWORD).status_code == 401
    # The account lookup uses username.lower() without stripping; the limiter
    # uses the same normalization, so the real key remains untouched.
    assert _login("10.0.0.1", alice, PASSWORD).status_code == 200


def test_non_positive_rate_limit_settings_are_rejected():
    from pydantic import ValidationError

    from app.config import Settings

    with pytest.raises(ValidationError):
        Settings(_env_file=None, FLUXCV_LOGIN_MAX_FAILURES=0)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, FLUXCV_REGISTER_WINDOW_SECONDS=0)
