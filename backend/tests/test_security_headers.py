"""Security response header tests (change prod-foundation).

Every HTTP response from the backend — health, docs, auth failures, 401/503
gate responses and business payloads — carries the unified security headers.
HSTS is only added for HTTPS requests (direct TLS or X-Forwarded-Proto from
the reverse proxy).
"""

from fastapi.testclient import TestClient

from app.main import app

EXPECTED_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; "
    "font-src 'self' data:; connect-src 'self'; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'; "
    "worker-src 'self' blob:"
)
BASE_HEADERS = {
    "content-security-policy": EXPECTED_CSP,
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}
HSTS = "max-age=31536000; includeSubDomains"


def _assert_base_headers(response):
    for name, value in BASE_HEADERS.items():
        assert response.headers.get(name) == value, name
    assert "max-age=31536000" not in response.headers.get("strict-transport-security", "")


def test_health_headers_without_https_have_no_hsts():
    client = TestClient(app)
    for path in ("/health", "/api/health"):
        response = client.get(path)
        assert response.status_code == 200
        _assert_base_headers(response)


def test_protected_unauthenticated_401_keeps_headers_and_body():
    client = TestClient(app)
    response = client.post("/api/auth/logout")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
    _assert_base_headers(response)


def test_auth_not_configured_503_keeps_headers(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", "")
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"username": "x", "password": "y"})
    assert response.status_code == 503
    assert response.json()["code"] == "AUTH_NOT_CONFIGURED"
    _assert_base_headers(response)


def test_validation_422_and_404_keep_headers(auth_user):
    invalid = TestClient(app).post(
        "/api/auth/register", json={"username": "x", "password": "y"}
    )
    assert invalid.status_code == 422
    _assert_base_headers(invalid)

    # Unknown paths under /api pass AuthGate first; a real session gets to the 404.
    authed = TestClient(app, headers={"Authorization": f"Bearer {auth_user['token']}"})
    missing = authed.get("/api/route-that-does-not-exist")
    assert missing.status_code == 404
    _assert_base_headers(missing)

    missing_public = authed.get("/health-not-found")
    assert missing_public.status_code == 404
    _assert_base_headers(missing_public)


def test_unhandled_exception_500_keeps_headers(auth_user):
    async def boom():
        raise RuntimeError("boom")

    app.add_api_route("/api/_test_boom", boom)
    try:
        client = TestClient(
            app,
            headers={"Authorization": f"Bearer {auth_user['token']}"},
            raise_server_exceptions=False,
        )
        response = client.get("/api/_test_boom")
        assert response.status_code == 500
        assert response.json()["code"] == "INTERNAL_ERROR"
        _assert_base_headers(response)
    finally:
        app.router.routes.pop()


def test_forwarded_https_adds_hsts():
    client = TestClient(app)
    response = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
    assert response.status_code == 200
    assert response.headers.get("strict-transport-security") == HSTS

    first_value_wins = client.get(
        "/api/health", headers={"X-Forwarded-Proto": "https, http"}
    )
    assert first_value_wins.headers.get("strict-transport-security") == HSTS

    plain = client.get("/api/health", headers={"X-Forwarded-Proto": "http"})
    assert "strict-transport-security" not in plain.headers


def test_direct_https_scheme_adds_hsts():
    client = TestClient(app, base_url="https://testserver")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("strict-transport-security") == HSTS
    for name, value in BASE_HEADERS.items():
        assert response.headers.get(name) == value


def test_cors_preflight_keeps_security_headers():
    client = TestClient(app)
    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
    for name, value in BASE_HEADERS.items():
        assert response.headers.get(name) == value, name


def test_existing_headers_are_not_duplicated():
    import asyncio

    from app.middleware.security_headers import SecurityHeadersMiddleware

    async def downstream(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"x-content-type-options", b"custom"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": b"ok"})

    captured = []

    async def capture(message):
        captured.append(message)

    middleware = SecurityHeadersMiddleware(downstream)
    asyncio.run(middleware({"type": "http", "scheme": "http", "headers": []}, None, capture))

    headers = captured[0]["headers"]
    names = [name for name, _ in headers]
    assert names.count(b"x-content-type-options") == 1
    assert dict(headers)[b"x-content-type-options"] == b"custom"
    assert names.count(b"content-security-policy") == 1
    assert names.count(b"strict-transport-security") == 0


def test_main_entrypoint_enables_reload_only_when_debug():
    import ast
    from pathlib import Path

    source = Path(__file__).resolve().parent.parent / "app" / "main.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    reload_values = []
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "reload":
            reload_values.append(ast.unparse(node.value))
    assert reload_values == ["settings.DEBUG"]
