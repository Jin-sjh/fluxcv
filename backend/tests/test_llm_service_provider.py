"""Provider-aware client creation: keyless local services and key checks."""

import inspect
import os
import subprocess
import sys
from pathlib import Path

import pytest

import conftest

from app.config import settings
from app.exceptions import LLMException
from app.services import llm_service

BACKEND_DIR = Path(__file__).resolve().parent.parent


class _FakeAsyncClient:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.api_key = kwargs.get("api_key")
        self.base_url = kwargs.get("base_url")
        self.max_retries = kwargs.get("max_retries")


class _FakeSyncClient(_FakeAsyncClient):
    pass


@pytest.fixture(autouse=True)
def _clean_clients(monkeypatch):
    llm_service.reset_clients()
    monkeypatch.setattr(llm_service, "AsyncOpenAI", _FakeAsyncClient)
    monkeypatch.setattr(llm_service, "OpenAI", _FakeSyncClient)
    yield
    llm_service.reset_clients()


@pytest.mark.parametrize(("provider", "base_url"), [
    ("ollama", "http://localhost:11434/v1"),
    ("vllm", "http://localhost:8000/v1"),
    ("custom", "http://127.0.0.1:9000/v1"),
    ("auto", "http://localhost:11434/v1"),
    ("auto", "http://127.0.0.1:9000/v1"),
])
def test_keyless_local_async_client_uses_placeholder_and_caches(monkeypatch, provider, base_url):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", provider)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", base_url)
    client = llm_service.get_async_openai_client()
    assert client.api_key == "not-needed"
    assert client.base_url == base_url
    assert client.max_retries == 0
    assert llm_service.get_async_openai_client() is client
    llm_service.reset_clients()
    assert llm_service.get_async_openai_client() is not client


@pytest.mark.parametrize(("provider", "base_url"), [
    ("ollama", "http://localhost:11434/v1"),
    ("vllm", "http://localhost:8000/v1"),
    ("custom", "http://127.0.0.1:9000/v1"),
    ("auto", "http://localhost:11434/v1"),
    ("auto", "http://127.0.0.1:9000/v1"),
])
def test_keyless_local_sync_client_uses_placeholder_and_caches(monkeypatch, provider, base_url):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", provider)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", base_url)
    client = llm_service.get_sync_openai_client()
    assert client.api_key == "not-needed"
    assert client.base_url == base_url
    assert client.max_retries == 0
    assert llm_service.get_sync_openai_client() is client
    llm_service.reset_clients()
    assert llm_service.get_sync_openai_client() is not client


@pytest.mark.parametrize(("provider", "base_url"), [
    ("openai", "https://api.openai.com/v1"),
    ("moonshot", "https://api.moonshot.cn/v1"),
    ("deepseek", "https://api.deepseek.com/v1"),
    ("custom", "https://remote.example.com/v1"),
])
def test_remote_provider_without_key_raises_not_configured(monkeypatch, provider, base_url):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", provider)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", base_url)
    with pytest.raises(LLMException):
        llm_service.get_async_openai_client()
    with pytest.raises(LLMException):
        llm_service.get_sync_openai_client()


@pytest.mark.parametrize(("provider", "base_url"), [
    ("openai", "https://api.openai.com/v1"),
    ("ollama", "http://localhost:11434/v1"),
])
def test_saved_key_is_used_even_for_local_provider(monkeypatch, provider, base_url):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "real-key-123")
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", provider)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", base_url)
    async_client = llm_service.get_async_openai_client()
    sync_client = llm_service.get_sync_openai_client()
    assert async_client.api_key == "real-key-123"
    assert sync_client.api_key == "real-key-123"


def test_create_async_client_signature_and_retries_unchanged(monkeypatch):
    signature = inspect.signature(llm_service.create_async_client)
    parameters = list(signature.parameters.values())
    assert [p.name for p in parameters] == ["api_key", "base_url"]
    assert parameters[1].default is None
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://default.example/v1")
    client = llm_service.create_async_client("temp-key")
    assert client.api_key == "temp-key"
    assert client.base_url == "https://default.example/v1"
    assert client.max_retries == 0
    explicit = llm_service.create_async_client("temp-key", "https://explicit.example/v1")
    assert explicit.base_url == "https://explicit.example/v1"


def test_startup_rejects_invalid_provider_from_env_file(tmp_path):
    env_file = tmp_path / "bad-provider.env"
    env_file.write_text("FLUXCV_PROVIDER=not-a-provider\n", encoding="utf-8")
    env = dict(os.environ)
    for key in (
        "FLUXCV_API_KEY",
        "FLUXCV_BASE_URL",
        "DEFAULT_MODEL",
        "INSTRUCTOR_MODEL",
        "FLUXCV_PROVIDER",
        "FLUXCV_PRICING_FILE",
        "FLUXCV_DATABASE_URL",
    ):
        env.pop(key, None)
    env["FLUXCV_ENV_FILE"] = str(env_file)
    env["DATA_DIR"] = str(tmp_path / "data")
    env["FLUXCV_DATABASE_URL"] = conftest.TEST_DATABASE_URL
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode != 0
    assert "ValueError" in result.stderr
    assert "服务提供商无效" in result.stderr
    assert "not-a-provider" not in result.stderr
