"""
Test setup for the characterization tests.

Isolation:
- DATA_DIR points at a temporary directory before the app is imported,
  so tests never read or write backend/data/.
- FLUXCV_ENV_FILE points at an empty temporary file before the app is
  imported, so tests never read the real backend/.env.
- The LLM API key is cleared after import, so no test can reach a real LLM
  service.
"""

import os
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_TEST_DATABASE_URL = "postgresql://postgres@127.0.0.1:5432/fluxcv_test"


def _resolve_test_database_url(environ=None) -> str:
    """Use only FLUXCV_TEST_DATABASE_URL and require a database ending in _test."""
    env = os.environ if environ is None else environ
    url = env.get("FLUXCV_TEST_DATABASE_URL") or DEFAULT_TEST_DATABASE_URL
    database_name = urlsplit(url).path.lstrip("/")
    if not database_name.endswith("_test"):
        raise RuntimeError(
            "FLUXCV_TEST_DATABASE_URL database name must end with _test"
        )
    return url


TEST_DATABASE_URL = _resolve_test_database_url()

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="fluxcv-tests-"))
os.environ["DATA_DIR"] = str(_TMP_ROOT / "data")
_TEST_ENV_FILE = _TMP_ROOT / "test.env"
_TEST_ENV_FILE.write_text("", encoding="utf-8")
os.environ["FLUXCV_ENV_FILE"] = str(_TEST_ENV_FILE)
os.environ["FLUXCV_DATABASE_URL"] = TEST_DATABASE_URL
os.environ["FLUXCV_SEED_DEMO_DATA"] = "false"

from app.config import settings  # noqa: E402

settings.DATA_DIR = _TMP_ROOT / "data"
settings.FLUXCV_API_KEY = None
settings.FLUXCV_SEED_DEMO_DATA = False

from app import database  # noqa: E402

assert database.DATA_DIR == _TMP_ROOT / "data", "tests must not touch backend/data"

from app.db.connection import close_database, get_connection  # noqa: E402
from app.db.migrations import apply_migrations  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import reset_clients  # noqa: E402
import app.config as app_config  # noqa: E402

_CONFIG_FIELDS = (
    "FLUXCV_API_KEY",
    "FLUXCV_BASE_URL",
    "DEFAULT_MODEL",
    "INSTRUCTOR_MODEL",
    "FLUXCV_PROVIDER",
    "FLUXCV_PRICING_FILE",
    "FLUXCV_ADMIN_TOKEN",
    "FLUXCV_DATABASE_URL",
    "FLUXCV_SEED_DEMO_DATA",
    "FLUXCV_SIGNUP_CREDITS",
    "DATA_DIR",
)
_ENV_VARS = (
    "FLUXCV_API_KEY",
    "FLUXCV_BASE_URL",
    "DEFAULT_MODEL",
    "INSTRUCTOR_MODEL",
    "FLUXCV_PROVIDER",
    "FLUXCV_PRICING_FILE",
    "FLUXCV_ENV_FILE",
    "FLUXCV_DATABASE_URL",
    "FLUXCV_SEED_DEMO_DATA",
    "FLUXCV_SIGNUP_CREDITS",
)

_BUSINESS_TABLES = (
    "accounts",
    "account_events",
    "credit_wallets",
    "credit_transactions",
    "user_profiles",
    "point_libraries",
    "point_library_backups",
    "resume_snapshots",
    "chat_sessions",
    "llm_usage_events",
)


@pytest.fixture(scope="session", autouse=True)
def _prepare_database():
    """Apply migrations once for the whole test session against the _test database."""
    try:
        apply_migrations()
    except Exception as exc:
        raise RuntimeError(
            "test PostgreSQL database is not ready; set FLUXCV_TEST_DATABASE_URL "
            "or start the default local test instance described in README"
        ) from exc
    yield


def pytest_sessionfinish(session, exitstatus):
    close_database()


@pytest.fixture(autouse=True)
def _restore_config():
    """Restore runtime settings, environment, ENV_PATH and file baseline."""
    saved_settings = {name: getattr(settings, name) for name in _CONFIG_FIELDS}
    saved_env_path = app_config.ENV_PATH
    saved_env = {name: os.environ.get(name) for name in _ENV_VARS}
    saved_env_signature = app_config._ENV_SIGNATURE
    saved_env_snapshot = dict(app_config._ENV_SNAPSHOT)
    settings.FLUXCV_API_KEY = None
    settings.FLUXCV_SIGNUP_CREDITS = 100
    reset_clients()
    yield
    for name, value in saved_settings.items():
        setattr(settings, name, value)
    app_config.ENV_PATH = saved_env_path
    for name, value in saved_env.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    app_config._ENV_SIGNATURE = saved_env_signature
    app_config._ENV_SNAPSHOT = saved_env_snapshot
    reset_clients()


@pytest.fixture(autouse=True)
def _clean_database(_restore_config):
    """Start each test from empty business tables, keeping schema_migrations."""
    tables = ", ".join(_BUSINESS_TABLES)
    with get_connection() as conn:
        conn.execute(f"TRUNCATE TABLE {tables} RESTART IDENTITY")
    yield


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    """Auth rate-limit counters live in a process singleton; isolate per test."""
    from app.services.rate_limit import clear_limiters

    clear_limiters()
    yield
    clear_limiters()


@pytest.fixture(autouse=True)
def _reset_suggestion_tasks():
    """Background suggestion tasks live in a module singleton; isolate per test."""
    from app.modules.resume_import.suggestion_tasks import suggestion_task_manager

    suggestion_task_manager.clear()
    yield
    suggestion_task_manager.clear()


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Fail any test that sends a real HTTP request (the LLM SDK uses httpx).

    The in-process TestClient uses its own transport and is not affected.
    """
    import httpx

    def blocked(self, *args, **kwargs):
        raise RuntimeError("network access is blocked in tests")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", blocked)


TEST_ADMIN_TOKEN = "test-admin-token-fixture"
TEST_JWT_SECRET = "test-jwt-secret-fixture-0123456789abcdef"


@pytest.fixture(autouse=True)
def _auth_secrets(monkeypatch):
    """Every test runs with a known admin token and JWT secret; the client below sends the admin token."""
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", TEST_ADMIN_TOKEN)
    monkeypatch.setattr(settings, "FLUXCV_JWT_SECRET", TEST_JWT_SECRET)


@pytest.fixture
def client():
    return TestClient(app, headers={"X-Admin-Token": TEST_ADMIN_TOKEN})


AUTH_PASSWORD = "super-secret-1"


@pytest.fixture
def auth_user(client):
    """A real registered session via POST /api/auth/register (no JWT stubbing)."""
    username = f"user_{uuid.uuid4().hex[:10]}"
    response = client.post(
        "/api/auth/register", json={"username": username, "password": AUTH_PASSWORD}
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def auth_headers(auth_user):
    """Bearer header for the session registered by auth_user."""
    return {"Authorization": f"Bearer {auth_user['token']}"}


@pytest.fixture
def auth_client(auth_user):
    """TestClient whose default Authorization header is auth_user's Bearer token.

    Business (session-face) tests use this instead of the admin-token client.
    """
    return TestClient(app, headers={"Authorization": f"Bearer {auth_user['token']}"})


@pytest.fixture
def uid(auth_user):
    """The session user's id, so path/body user_id always matches the session."""
    return auth_user["user_id"]


@pytest.fixture
def make_user(client):
    """Factory for additional sessions: returns (auth_user-like payload, TestClient with its Bearer)."""

    def _make():
        username = f"user_{uuid.uuid4().hex[:10]}"
        response = client.post(
            "/api/auth/register", json={"username": username, "password": AUTH_PASSWORD}
        )
        assert response.status_code == 201, response.text
        user = response.json()
        return user, TestClient(app, headers={"Authorization": f"Bearer {user['token']}"})

    return _make
