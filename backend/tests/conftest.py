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
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="fluxcv-tests-"))
os.environ["DATA_DIR"] = str(_TMP_ROOT / "data")
_TEST_ENV_FILE = _TMP_ROOT / "test.env"
_TEST_ENV_FILE.write_text("", encoding="utf-8")
os.environ["FLUXCV_ENV_FILE"] = str(_TEST_ENV_FILE)

from app.config import settings  # noqa: E402

settings.DATA_DIR = _TMP_ROOT / "data"
settings.FLUXCV_API_KEY = None

from app import database  # noqa: E402

assert database.DATA_DIR == _TMP_ROOT / "data", "tests must not touch backend/data"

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
)


@pytest.fixture(autouse=True)
def _restore_config():
    """Restore runtime settings, environment, ENV_PATH and file baseline."""
    saved_settings = {name: getattr(settings, name) for name in _CONFIG_FIELDS}
    saved_env_path = app_config.ENV_PATH
    saved_env = {name: os.environ.get(name) for name in _ENV_VARS}
    saved_env_signature = app_config._ENV_SIGNATURE
    saved_env_snapshot = dict(app_config._ENV_SNAPSHOT)
    settings.FLUXCV_API_KEY = None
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
