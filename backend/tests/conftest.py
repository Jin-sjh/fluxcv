"""
Test setup for the characterization tests.

Isolation:
- DATA_DIR points at a temporary directory before the app is imported,
  so tests never read or write backend/data/.
- The LLM API key is cleared after import (app/config.py loads backend/.env
  and overrides the environment), so no test can reach a real LLM service.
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

from app.config import settings  # noqa: E402

settings.DATA_DIR = _TMP_ROOT / "data"
settings.FLUXCV_API_KEY = None

from app import database  # noqa: E402

assert database.DATA_DIR == _TMP_ROOT / "data", "tests must not touch backend/data"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import reset_clients  # noqa: E402


@pytest.fixture(autouse=True)
def _no_llm_key():
    settings.FLUXCV_API_KEY = None
    reset_clients()
    yield
    settings.FLUXCV_API_KEY = None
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


@pytest.fixture(autouse=True)
def _admin_token(monkeypatch):
    """Every test runs with a known admin token; the client below sends it."""
    monkeypatch.setattr(settings, "FLUXCV_ADMIN_TOKEN", TEST_ADMIN_TOKEN)


@pytest.fixture
def client():
    return TestClient(app, headers={"X-Admin-Token": TEST_ADMIN_TOKEN})
