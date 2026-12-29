"""
Admin-token access control (change api-access-control).

Every /api route needs FLUXCV_ADMIN_TOKEN except the open list. These tests
use their own TestClient without default headers, so each request states its
own token (or none).
"""

import logging

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, settings
from app.main import app
from app.security import OPS_REQUESTS

TOKEN = "test-admin-token-123"

OPEN_ROUTES = {
    ("GET", "/health"),
    ("GET", "/api/health"),
    ("GET", "/api/tags/vocabulary"),
    ("GET", "/api/scenarios"),
    # user-auth: register/login are public; logout/change-password stay gated
    # (401 without a session, so the sweep still covers them).
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/login"),
    ("GET", "/docs"),
    ("GET", "/redoc"),
    ("GET", "/openapi.json"),
}

ALLOWED_ORIGIN = "http://localhost:3000"
FOREIGN_ORIGIN = "https://evil.example"


@pytest.fixture
def token_set(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", TOKEN)
    return TOKEN


@pytest.fixture
def token_unset(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", None)


@pytest.fixture
def raw_client():
    return TestClient(app)


def _all_api_routes():
    """(path, method) for every route under /api, read from the real route table."""
    pairs = []
    for route in app.router.routes:
        if type(route).__name__ == "_IncludedRouter":
            for ctx in route.effective_route_contexts():
                for method in ctx.methods:
                    pairs.append((ctx.path, method))
        elif getattr(route, "methods", None) and getattr(route, "path", None):
            for method in route.methods:
                pairs.append((route.path, method))
    return [(p, m) for p, m in pairs if p.startswith("/api")]


def _fill_params(path):
    out = []
    for part in path.split("/"):
        if part.startswith("{") and part.endswith("}"):
            out.append("probe")
        else:
            out.append(part)
    return "/".join(out)


# ---- routing coverage ----------------------------------------------------

def test_route_table_is_discovered():
    pairs = _all_api_routes()
    assert len(pairs) >= 47, "route discovery found too few routes"


def test_ops_requests_lists_existing_and_governance_routes_exactly():
    assert OPS_REQUESTS == {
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
    }


def test_every_api_route_requires_token_except_open_list(token_set, raw_client):
    failures = []
    for path, method in _all_api_routes():
        if (method, path) in OPEN_ROUTES:
            continue
        url = _fill_params(path)
        resp = raw_client.request(method, url)
        if resp.status_code != 401:
            failures.append(f"{method} {path} -> {resp.status_code}")
    assert failures == [], "unprotected routes:\n" + "\n".join(failures)


def test_open_routes_work_without_token(token_set, raw_client):
    assert raw_client.get("/health").status_code == 200
    assert raw_client.get("/api/health").status_code == 200
    assert raw_client.get("/api/scenarios").status_code == 200
    assert raw_client.get("/docs").status_code == 200
    assert raw_client.get("/openapi.json").status_code == 200


def test_vocabulary_not_shadowed_by_user_route(token_set, raw_client):
    resp = raw_client.get("/api/tags/vocabulary")
    assert resp.status_code == 200
    body = resp.json()
    assert "domains" in body and "tags" in body, "must return the vocabulary body"


# ---- token acceptance and rejection --------------------------------------

def test_missing_token_returns_401(token_set, raw_client):
    resp = raw_client.get("/api/profiles")
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_wrong_token_returns_401(token_set, raw_client):
    resp = raw_client.get("/api/profiles", headers={"X-Admin-Token": "nope"})
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_x_admin_token_header_accepted(token_set, raw_client):
    resp = raw_client.get("/api/profiles", headers={"X-Admin-Token": TOKEN})
    assert resp.status_code == 200


def test_bearer_token_accepted(token_set, raw_client):
    resp = raw_client.get("/api/profiles", headers={"Authorization": f"Bearer {TOKEN}"})
    assert resp.status_code == 200


def test_blank_x_admin_token_falls_back_to_bearer(token_set, raw_client):
    resp = raw_client.get(
        "/api/profiles",
        headers={"X-Admin-Token": "", "Authorization": f"Bearer {TOKEN}"},
    )
    assert resp.status_code == 200


def test_wrong_bearer_alone_returns_401(token_set, raw_client):
    resp = raw_client.get("/api/profiles", headers={"Authorization": "Bearer nope"})
    assert resp.status_code == 401


def test_blank_bearer_value_returns_401(token_set, raw_client):
    resp = raw_client.get("/api/profiles", headers={"Authorization": "Bearer "})
    assert resp.status_code == 401


def test_non_ascii_token_is_401_not_500(token_set, raw_client):
    # Raw UTF-8 bytes on the wire: Starlette decodes them as latin-1 (see app/security.py).
    resp = raw_client.get("/api/profiles", headers={b"x-admin-token": "令牌".encode("utf-8")})
    assert resp.status_code == 401


def test_post_without_body_or_token_returns_401_not_422(token_set, raw_client):
    resp = raw_client.post("/api/experience/structure")
    assert resp.status_code == 401


def test_malformed_json_without_token_returns_401_not_422(token_set, raw_client):
    # The token check runs before the body is parsed, so a broken body gets 401, not a validation error.
    resp = raw_client.post(
        "/api/experience/structure",
        content=b"{bad",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_unknown_api_path_without_token_returns_401(token_set, raw_client):
    # Default deny: an unknown path is not a way to probe for routes.
    assert raw_client.get("/api/does-not-exist").status_code == 401


def test_401_from_gate_keeps_cors_header_for_allowed_origin(token_set, raw_client):
    resp = raw_client.get("/api/profiles", headers={"Origin": ALLOWED_ORIGIN})
    assert resp.status_code == 401
    assert resp.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN


def test_trailing_slash_and_double_slash_do_not_bypass(token_set, raw_client):
    for url in ("/api/profiles/", "//api/profiles", "/api/profile/probe/"):
        resp = raw_client.get(url, follow_redirects=False)
        assert resp.status_code != 200, f"{url} returned data without a token"


# ---- unset server token ----------------------------------------------------

def test_unset_token_returns_503_even_with_a_token(token_unset, raw_client):
    resp = raw_client.get("/api/profiles", headers={"X-Admin-Token": TOKEN})
    assert resp.status_code == 503
    assert resp.json()["code"] == "ADMIN_TOKEN_NOT_CONFIGURED"


def test_blank_token_counts_as_unset(monkeypatch, raw_client):
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", "   ")
    resp = raw_client.get("/api/profiles", headers={"X-Admin-Token": "   "})
    assert resp.status_code == 503


def test_startup_warns_without_token_and_not_the_value(monkeypatch, caplog):
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", None)
    with caplog.at_level(logging.WARNING):
        with TestClient(app):
            pass
    messages = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("FLUXCV_ADMIN_TOKEN" in m for m in messages)


# ---- leakage and log level ---------------------------------------------------

def test_token_not_echoed_in_responses(token_set, raw_client):
    wrong = "WRONG-SECRET-VALUE"
    resp = raw_client.get("/api/profiles", headers={"X-Admin-Token": wrong})
    assert wrong not in resp.text
    assert TOKEN not in resp.text
    ok = raw_client.get("/api/profiles", headers={"X-Admin-Token": TOKEN})
    assert TOKEN not in ok.text


def test_auth_failures_logged_as_warning_without_token(token_set, raw_client, caplog):
    wrong = "WRONG-SECRET-VALUE"
    with caplog.at_level(logging.DEBUG):
        raw_client.get("/api/profiles", headers={"X-Admin-Token": wrong})
    records = list(caplog.records)
    assert not [r for r in records if r.levelno >= logging.ERROR], "auth failure must not log ERROR"
    assert any(r.levelno == logging.WARNING for r in records)
    for r in records:
        assert wrong not in r.getMessage() and TOKEN not in r.getMessage()


# ---- CORS (middleware reads CORS_ORIGINS at import; the default applies here)

def test_cors_default_origins_are_local_only():
    default = Settings.model_fields["CORS_ORIGINS"].default
    origins = [o.strip() for o in default.split(",")]
    assert "http://localhost:3000" in origins
    assert "http://127.0.0.1:3000" in origins
    assert not any("qoder.com" in o or "aicoding" in o for o in origins)


def test_cors_allowed_origin_is_echoed(token_set, raw_client):
    resp = raw_client.options(
        "/api/profiles",
        headers={"Origin": ALLOWED_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert resp.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN


def test_cors_foreign_origin_not_allowed(token_set, raw_client):
    resp = raw_client.options(
        "/api/profiles",
        headers={"Origin": FOREIGN_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in resp.headers


def test_cors_never_allows_credentials(token_set, raw_client):
    resp = raw_client.options(
        "/api/profiles",
        headers={"Origin": ALLOWED_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-credentials" not in resp.headers
