"""Gateway double-gate tests (change user-auth, task 1.5).

The ops face (config/test-connection/profiles) keeps the admin token; every
other /api path needs a Bearer login session resolved by the ASGI gate, which
hangs the identity on request.state for require_current_user. Auth
register/login are public.

Regression basis: knowledge.md checklist from api-access-control (auth before
body parse, 401 not 404 on unknown paths, CORS headers on 401, OPTIONS pass).
"""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.connection import get_connection
from app.main import app
from app.services import accounts

SECRET = "test-secret-for-gate-tests-0123456789"
ADMIN_TOKEN = "test-admin-token-for-gate-tests"
ALLOWED_ORIGIN = "http://localhost:3000"

PASSWORD = "super-secret-1"


@pytest.fixture(autouse=True)
def _gate_secrets(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", SECRET)
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", ADMIN_TOKEN)


@pytest.fixture
def raw_client():
    return TestClient(app)


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _register(client, username="gate_user"):
    resp = client.post("/api/auth/register", json={"username": username, "password": PASSWORD})
    assert resp.status_code == 201
    body = resp.json()
    return body["token"], body["user_id"]


# ---- session face ------------------------------------------------------------

def test_valid_session_reaches_business_route(raw_client):
    token, user_id = _register(raw_client)

    resp = raw_client.get(f"/api/points/{user_id}", headers=_bearer(token))

    assert resp.status_code == 200


def test_business_route_without_session_is_401(raw_client):
    resp = raw_client.get("/api/points/probe")

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_admin_token_alone_does_not_open_business(raw_client):
    resp = raw_client.get("/api/points/probe", headers={"X-Admin-Token": ADMIN_TOKEN})

    assert resp.status_code == 401


def test_admin_token_alone_does_not_open_session_balance(raw_client):
    resp = raw_client.get(
        "/api/credits/balance", headers={"X-Admin-Token": ADMIN_TOKEN}
    )

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_valid_session_does_not_open_ops_face(raw_client):
    token, _ = _register(raw_client)

    resp = raw_client.get("/api/config", headers=_bearer(token))

    assert resp.status_code == 401


def test_garbage_bearer_token_is_401(raw_client):
    resp = raw_client.get("/api/points/probe", headers=_bearer("not-a-jwt"))

    assert resp.status_code == 401


def test_malformed_json_without_session_is_401_not_422(raw_client):
    resp = raw_client.post(
        "/api/experience/structure",
        content=b"{bad",
        headers={"Content-Type": "application/json"},
    )

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_empty_body_post_without_session_is_401_not_422(raw_client):
    resp = raw_client.post("/api/experience/structure")

    assert resp.status_code == 401


def test_malformed_json_with_valid_session_is_422(raw_client):
    token, _ = _register(raw_client)

    resp = raw_client.post(
        "/api/experience/structure",
        content=b"{bad",
        headers={"Content-Type": "application/json", **_bearer(token)},
    )

    assert resp.status_code == 422


def test_unknown_api_path_without_session_is_401_not_404(raw_client):
    resp = raw_client.get("/api/does-not-exist")

    assert resp.status_code == 401


def test_options_preflight_passes_without_session(raw_client):
    resp = raw_client.options(
        "/api/points/probe",
        headers={"Origin": ALLOWED_ORIGIN, "Access-Control-Request-Method": "GET"},
    )

    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN


def test_401_from_gate_keeps_cors_header(raw_client):
    resp = raw_client.get("/api/points/probe", headers={"Origin": ALLOWED_ORIGIN})

    assert resp.status_code == 401
    assert resp.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN


def test_revoked_session_rejected_at_gate(raw_client):
    token, user_id = _register(raw_client)
    assert raw_client.post("/api/auth/logout", headers=_bearer(token)).status_code == 200

    resp = raw_client.get(f"/api/points/{user_id}", headers=_bearer(token))

    assert resp.status_code == 401


def test_disabled_status_rejected_at_gate_even_when_version_and_sid_match(raw_client):
    token, user_id = _register(raw_client)
    with get_connection() as connection:
        connection.execute(
            "UPDATE accounts SET status = 'disabled' WHERE user_id = %s",
            (user_id,),
        )

    resp = raw_client.get(f"/api/points/{user_id}", headers=_bearer(token))

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_deleted_account_session_rejected_at_gate(raw_client):
    token, user_id = _register(raw_client)
    accounts.delete_account(user_id, "user request")

    resp = raw_client.get(f"/api/points/{user_id}", headers=_bearer(token))

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_secret_unset_gives_503_on_business_and_auth(monkeypatch, raw_client):
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", "")

    business = raw_client.get("/api/points/probe")
    login = raw_client.post("/api/auth/login", json={"username": "gate_user", "password": PASSWORD})
    register = raw_client.post("/api/auth/register", json={"username": "gate_user", "password": PASSWORD})

    assert business.status_code == 503
    assert business.json()["code"] == "AUTH_NOT_CONFIGURED"
    assert login.status_code == 503
    assert register.status_code == 503


def test_startup_warns_when_jwt_secret_unset(monkeypatch, caplog):
    # Spec scenario "启动时警告": unset secret warns at startup, without leaking the value.
    import logging

    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", None)
    with caplog.at_level(logging.WARNING, logger="app.main"):
        with TestClient(app):
            pass

    jwt_warnings = [r for r in caplog.records if "FLUXCV_JWT_SECRET is not set" in r.getMessage()]
    assert jwt_warnings
    assert all(SECRET not in r.getMessage() for r in jwt_warnings)


# ---- ops face ----------------------------------------------------------------

def test_ops_face_without_admin_token_is_401(raw_client):
    for method, url in (
        ("GET", "/api/config"),
        ("POST", "/api/config"),
        ("DELETE", "/api/config/api-key"),
        ("POST", "/api/test-connection"),
        ("GET", "/api/profiles"),
        ("GET", "/api/admin/accounts"),
        ("GET", "/api/admin/account-events"),
        ("POST", "/api/admin/accounts/disable"),
        ("POST", "/api/admin/accounts/enable"),
        ("POST", "/api/admin/accounts/revoke-sessions"),
        ("POST", "/api/admin/accounts/delete"),
        ("GET", "/api/admin/credits"),
        ("GET", "/api/admin/credit-transactions"),
        ("POST", "/api/admin/credits/adjust"),
    ):
        resp = raw_client.request(method, url)
        assert resp.status_code == 401, f"{method} {url} -> {resp.status_code}"


def test_valid_session_does_not_open_admin_governance_routes(raw_client):
    token, _ = _register(raw_client)
    headers = _bearer(token)

    assert raw_client.get("/api/admin/accounts", headers=headers).status_code == 401
    assert (
        raw_client.get("/api/admin/account-events", headers=headers).status_code
        == 401
    )
    for action in ("disable", "enable", "revoke-sessions", "delete"):
        resp = raw_client.post(
            f"/api/admin/accounts/{action}",
            headers=headers,
            json={"user_id": "probe"},
        )
        assert resp.status_code == 401, action

    assert raw_client.get("/api/admin/credits", headers=headers).status_code == 401
    assert (
        raw_client.get("/api/admin/credit-transactions", headers=headers).status_code
        == 401
    )
    adjust = raw_client.post(
        "/api/admin/credits/adjust",
        headers=headers,
        json={"user_id": "probe", "delta": 1, "reason": "probe"},
    )
    assert adjust.status_code == 401


def test_ops_face_with_admin_token_passes_gate(raw_client):
    ok = raw_client.get("/api/config", headers={"X-Admin-Token": ADMIN_TOKEN})
    profiles = raw_client.get("/api/profiles", headers={"X-Admin-Token": ADMIN_TOKEN})
    post_config = raw_client.post("/api/config", headers={"X-Admin-Token": ADMIN_TOKEN})
    delete_key = raw_client.delete("/api/config/api-key", headers={"X-Admin-Token": ADMIN_TOKEN})
    test_conn = raw_client.post("/api/test-connection", headers={"X-Admin-Token": ADMIN_TOKEN})
    accounts = raw_client.get(
        "/api/admin/accounts", headers={"X-Admin-Token": ADMIN_TOKEN}
    )
    events = raw_client.get(
        "/api/admin/account-events", headers={"X-Admin-Token": ADMIN_TOKEN}
    )
    disable = raw_client.post(
        "/api/admin/accounts/disable",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        json={"user_id": "user_missing"},
    )
    credit_accounts = raw_client.get(
        "/api/admin/credits", headers={"X-Admin-Token": ADMIN_TOKEN}
    )
    credit_transactions = raw_client.get(
        "/api/admin/credit-transactions", headers={"X-Admin-Token": ADMIN_TOKEN}
    )
    credit_adjust = raw_client.post(
        "/api/admin/credits/adjust",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        json={"user_id": "user_missing", "delta": 1, "reason": "probe"},
    )

    assert ok.status_code == 200
    assert profiles.status_code == 200
    assert accounts.status_code == 200
    assert events.status_code == 200
    assert disable.status_code == 404
    assert credit_accounts.status_code == 200
    assert credit_transactions.status_code == 200
    assert credit_adjust.status_code == 404
    for resp in (post_config, delete_key, test_conn):
        assert resp.status_code != 401, "admin token must pass the gate"
