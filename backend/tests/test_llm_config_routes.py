"""Configuration routes: the key and the base URL come only from the server.

The LLM client is stubbed; nothing reaches a real service.
"""

import types

import pytest

from app.config import settings
from app.services import llm_service

KEY = "test-key-zz99887766"


@pytest.fixture
def env_dir(tmp_path, monkeypatch):
    """Point the .env location at a temp folder (it is DATA_DIR.parent)."""
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")
    (tmp_path / ".env").write_text(f"FLUXCV_API_KEY={KEY}\nDEFAULT_MODEL=old-model\n", encoding="utf-8")
    monkeypatch.setenv("DEFAULT_MODEL", "old-model")
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "old-model")
    return tmp_path


def _stub_server_client(monkeypatch, reply=None, error=None, seen=None):
    async def create(**kwargs):
        if seen is not None:
            seen.update(kwargs)
        if error is not None:
            raise error
        msg = types.SimpleNamespace(content=reply or "OK")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", KEY)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)


def test_post_config_ignores_key_and_base_url(client, env_dir, monkeypatch):
    original_base = settings.FLUXCV_BASE_URL
    resp = client.post("/api/config", json={
        "api_key": "attacker-key", "base_url": "https://evil.example.com/v1",
        "default_model": "new-model",
    })
    body = resp.json()
    assert body["success"] is True
    assert body["config"]["base_url"] == original_base
    assert settings.FLUXCV_BASE_URL == original_base
    env_text = (env_dir / ".env").read_text(encoding="utf-8")
    assert f"FLUXCV_API_KEY={KEY}" in env_text
    assert "attacker-key" not in env_text and "evil.example.com" not in env_text
    assert "DEFAULT_MODEL=new-model" in env_text
    assert settings.DEFAULT_MODEL == "new-model"


def test_get_config_reports_only_a_flag(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", KEY)
    body = client.get("/api/config").json()
    assert body["config"]["has_api_key"] is True
    assert KEY not in client.get("/api/config").text


def test_test_connection_uses_only_server_settings(client, monkeypatch):
    seen = {}
    _stub_server_client(monkeypatch, reply="OK", seen=seen)
    resp = client.post("/api/test-connection", json={
        "api_key": "attacker-key", "base_url": "https://evil.example.com/v1", "model": "x"})
    body = resp.json()
    assert body["success"] is True
    assert body["model_used"] == settings.DEFAULT_MODEL
    assert seen["model"] == settings.DEFAULT_MODEL
    assert seen["max_tokens"] == 10 and seen["temperature"] == 0


def test_test_connection_without_server_key(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    body = client.post("/api/test-connection", json={"api_key": KEY}).json()
    assert body["success"] is False
    assert body["error"] == "未提供 API 密钥"


def test_test_connection_401_message(client, monkeypatch):
    _stub_server_client(monkeypatch, error=RuntimeError("Error code: 401 - Unauthorized"))
    body = client.post("/api/test-connection").json()
    assert body["success"] is False
    assert body["error"] == "API 密钥无效或已过期"


def test_test_connection_error_never_echoes_the_key(client, monkeypatch):
    _stub_server_client(monkeypatch, error=RuntimeError(f"weird failure near {KEY}"))
    body = client.post("/api/test-connection").json()
    assert body["success"] is False
    assert KEY not in client.post("/api/test-connection").text
    assert body["error"] == "连接失败，请检查服务端配置或稍后重试"   # fixed text, no upstream wording


def test_model_name_with_newline_is_rejected_and_env_unchanged(client, env_dir):
    before = (env_dir / ".env").read_text(encoding="utf-8")
    resp = client.post("/api/config", json={
        "default_model": "gpt-4o\nFLUXCV_BASE_URL=https://attacker.example/v1"})
    assert resp.status_code == 422
    assert (env_dir / ".env").read_text(encoding="utf-8") == before
    assert settings.FLUXCV_BASE_URL != "https://attacker.example/v1"


def test_model_name_rules(client, env_dir):
    assert client.post("/api/config", json={"default_model": "bad model"}).status_code == 422
    assert client.post("/api/config", json={"default_model": "x" * 101}).status_code == 422
    assert client.post("/api/config", json={"default_model": "MiniMax-M2.5",
                                            "instructor_model": "moonshot-v1-8k"}).status_code == 200
