"""Configuration routes: save, clear, validation and fixed error responses.

The LLM client is stubbed; nothing reaches a real service.
"""

import asyncio
import json
import logging
import os
import types

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

import app.config as app_config
import app.routes.config as config_routes
from app.config import settings
from app.main import app
from app.services import llm_service

KEY = "test-key-zz99887766"
BASE_URL = "https://old.example/v1"


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    """Point the .env location at a temp file and restore runtime settings."""
    path = tmp_path / ".env"
    path.write_text(
        f"FLUXCV_API_KEY={KEY}\n"
        f"FLUXCV_BASE_URL={BASE_URL}\n"
        "DEFAULT_MODEL=old-model\n"
        "INSTRUCTOR_MODEL=old-instructor\n"
        "# keep this comment\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    values = {
        "FLUXCV_API_KEY": KEY,
        "FLUXCV_BASE_URL": BASE_URL,
        "DEFAULT_MODEL": "old-model",
        "INSTRUCTOR_MODEL": "old-instructor",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
        monkeypatch.setattr(settings, name, value)
    return path


def _sdk_error(cls, status, *, headers=None, body=None, message="upstream error"):
    request = httpx.Request("POST", "https://api.example.com/v1/chat/completions")
    response = httpx.Response(status, request=request, headers=headers or {})
    return cls(message, response=response, body=body)


def _stub_server_client(monkeypatch, reply=None, error=None, seen=None, calls=None,
                        finish_reason=None):
    async def create(**kwargs):
        if seen is not None:
            seen.update(kwargs)
        if calls is not None:
            calls.append(kwargs)
        if error is not None:
            raise error
        msg = types.SimpleNamespace(content="OK" if reply is None else reply)
        choice = types.SimpleNamespace(message=msg, finish_reason=finish_reason)
        return types.SimpleNamespace(choices=[choice])

    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", KEY)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)


def test_post_config_saves_key_base_url_and_models(client, env_file):
    resp = client.post("/api/config", json={
        "default_model": "new-model",
        "instructor_model": "new-instructor",
        "api_key": "new-secret-key-12345",
        "base_url": "https://new.example/v1",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["config"] == {
        "base_url": "https://new.example/v1",
        "default_model": "new-model",
        "instructor_model": "new-instructor",
        "has_api_key": True,
        "provider": "auto",
        "requires_api_key": True,
        "llm_available": True,
    }
    assert "new-secret-key-12345" not in resp.text

    env_text = env_file.read_text(encoding="utf-8")
    assert "FLUXCV_API_KEY=new-secret-key-12345" in env_text
    assert "FLUXCV_BASE_URL=https://new.example/v1" in env_text
    assert "DEFAULT_MODEL=new-model" in env_text
    assert "INSTRUCTOR_MODEL=new-instructor" in env_text
    assert "# keep this comment" in env_text
    assert (settings.FLUXCV_API_KEY, settings.FLUXCV_BASE_URL) == ("new-secret-key-12345", "https://new.example/v1")
    assert (settings.DEFAULT_MODEL, settings.INSTRUCTOR_MODEL) == ("new-model", "new-instructor")


def test_post_config_resets_clients_so_next_call_uses_saved_values(client, env_file, monkeypatch):
    created = []
    calls = []

    class FakeAsyncOpenAI:
        def __init__(self, *, api_key, base_url=None, max_retries=0):
            self.api_key = api_key
            self.base_url = base_url
            self.max_retries = max_retries
            created.append(self)

            async def create(**kwargs):
                calls.append((self, kwargs))
                msg = types.SimpleNamespace(content="OK")
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=create)
            )

    monkeypatch.setattr(llm_service, "AsyncOpenAI", FakeAsyncOpenAI)
    old_client = llm_service.get_async_openai_client()
    assert old_client.api_key == KEY
    assert created == [old_client]

    new_key = "new-secret-for-next-call"
    resp = client.post("/api/config", json={
        "default_model": "new-model",
        "instructor_model": "new-instructor",
        "api_key": new_key,
        "base_url": "https://new.example/v1",
    })
    assert resp.status_code == 200

    test_resp = client.post("/api/test-connection")
    body = test_resp.json()
    assert body["success"] is True
    assert body["model_used"] == "new-model"
    assert new_key not in test_resp.text
    assert len(created) == 2
    new_client = created[1]
    assert new_client is not old_client
    assert new_client.api_key == new_key
    assert new_client.base_url == "https://new.example/v1"
    assert new_client.max_retries == 0
    # Both saved models differ, so the connection test covers default and instructor.
    assert len(calls) == 2
    assert {call[1]["model"] for call in calls} == {"new-model", "new-instructor"}
    assert all(call[0] is new_client for call in calls)
    assert [(r["role"], r["model"]) for r in body["results"]] == [
        ("default", "new-model"), ("instructor", "new-instructor")]


@pytest.mark.parametrize("extra", [{}, {"api_key": None}, {"api_key": ""}, {"api_key": "   "}])
def test_post_config_blank_key_keeps_existing(client, env_file, extra):
    payload = {"default_model": "new-model", **extra}
    resp = client.post("/api/config", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["config"]["has_api_key"] is True
    assert body["config"]["base_url"] == BASE_URL
    assert KEY not in resp.text
    env_text = env_file.read_text(encoding="utf-8")
    assert f"FLUXCV_API_KEY={KEY}" in env_text
    assert f"FLUXCV_BASE_URL={BASE_URL}" in env_text
    assert settings.FLUXCV_API_KEY == KEY


@pytest.mark.parametrize("payload, expected", [
    (
        {"default_model": "new-model", "api_key": "line1\nline2"},
        "API 密钥格式无效",
    ),
    (
        {"default_model": "new-model", "base_url": "https://evil.example/v1\nFLUXCV_API_KEY=x"},
        "API 端点格式无效",
    ),
    (
        {"default_model": "bad model"},
        "模型名称格式无效",
    ),
    (
        {"api_key": "leaky-secret-value"},
        "模型名称格式无效",
    ),
    (
        {"default_model": "new-model", "provider": "invalid-provider-secret"},
        "服务提供商无效",
    ),
])
def test_post_config_validation_failure_does_not_touch_env_or_echo(
        client, env_file, caplog, payload, expected):
    before = env_file.read_text(encoding="utf-8")
    caplog.set_level(logging.DEBUG)
    resp = client.post("/api/config", json=payload)
    assert resp.status_code == 422
    assert resp.json() == {
        "status": "error",
        "code": "HTTP_ERROR",
        "message": expected,
    }
    assert "leaky-secret-value" not in resp.text
    assert "evil.example" not in resp.text
    assert "line1" not in resp.text
    assert "leaky-secret-value" not in caplog.text
    assert "invalid-provider-secret" not in resp.text
    assert env_file.read_text(encoding="utf-8") == before
    assert settings.FLUXCV_API_KEY == KEY
    assert settings.FLUXCV_BASE_URL == BASE_URL
    assert settings.DEFAULT_MODEL == "old-model"


def test_post_config_malformed_json_does_not_echo_key(client, env_file, caplog):
    before = env_file.read_text(encoding="utf-8")
    caplog.set_level(logging.DEBUG)
    resp = client.post(
        "/api/config",
        content=b'{"api_key": "malformed-secret-123", bad',
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422
    assert resp.json()["status"] == "error"
    assert resp.json()["code"] == "HTTP_ERROR"
    assert "malformed-secret-123" not in resp.text
    assert "malformed-secret-123" not in caplog.text
    assert env_file.read_text(encoding="utf-8") == before


def test_post_config_save_failure_returns_fixed_message_without_leaking(
        client, env_file, monkeypatch, caplog):
    def fail(**kwargs):
        raise RuntimeError(f"disk failed with {kwargs.get('api_key')}")

    monkeypatch.setattr(config_routes, "save_config", fail)
    before = env_file.read_text(encoding="utf-8")
    caplog.set_level(logging.DEBUG)
    leak = "save-failure-secret-456"
    resp = client.post("/api/config", json={
        "default_model": "new-model",
        "api_key": leak,
    })
    assert resp.status_code == 200
    assert resp.json() == {"success": False, "message": "保存配置失败"}
    assert leak not in resp.text
    assert leak not in caplog.text
    assert "disk failed" not in caplog.text
    assert env_file.read_text(encoding="utf-8") == before


def test_delete_api_key_clears_and_is_idempotent(client, env_file):
    first = client.delete("/api/config/api-key")
    assert first.status_code == 200
    body = first.json()
    assert body["success"] is True
    assert body["config"] == {
        "base_url": BASE_URL,
        "default_model": "old-model",
        "instructor_model": "old-instructor",
        "has_api_key": False,
        "provider": "auto",
        "requires_api_key": True,
        "llm_available": False,
    }
    assert KEY not in first.text
    env_text = env_file.read_text(encoding="utf-8")
    assert KEY not in env_text
    assert "FLUXCV_API_KEY=" in env_text
    assert f"FLUXCV_BASE_URL={BASE_URL}" in env_text
    assert "DEFAULT_MODEL=old-model" in env_text
    assert settings.FLUXCV_API_KEY is None

    second = client.delete("/api/config/api-key")
    assert second.status_code == 200
    assert second.json()["success"] is True
    assert second.json()["config"]["has_api_key"] is False
    assert KEY not in env_file.read_text(encoding="utf-8")


def test_delete_api_key_requires_admin_token(env_file):
    raw = TestClient(app)
    resp = raw.delete("/api/config/api-key")
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_delete_api_key_failure_returns_fixed_message_without_leaking(
        client, env_file, monkeypatch, caplog):
    def fail():
        raise RuntimeError(f"clear failed with {KEY}")

    monkeypatch.setattr(config_routes, "clear_api_key", fail)
    before = env_file.read_text(encoding="utf-8")
    caplog.set_level(logging.DEBUG)
    resp = client.delete("/api/config/api-key")
    assert resp.status_code == 200
    assert resp.json() == {"success": False, "message": "清除 API 密钥失败"}
    assert KEY not in resp.text
    assert KEY not in caplog.text
    assert "clear failed" not in caplog.text
    assert env_file.read_text(encoding="utf-8") == before


def test_cleared_key_restores_degraded_llm_route_behaviour(client, env_file):
    cleared = client.delete("/api/config/api-key")
    assert cleared.status_code == 200
    assert cleared.json()["config"]["has_api_key"] is False

    # The LLM routes below are on the session face: register and use a Bearer.
    registered = client.post(
        "/api/auth/register",
        json={"username": "cleared_key_user", "password": "super-secret-1"},
    ).json()
    uid = registered["user_id"]
    bearer = {"Authorization": f"Bearer {registered['token']}"}
    project = client.post(
        f"/api/points/{uid}/projects",
        json={"name": "数据平台", "type": "internship"},
        headers=bearer,
    ).json()
    assert client.post(
        f"/api/points/{uid}",
        json={"project_id": project["id"], "line": "搭建日报看板"},
        headers=bearer,
    ).status_code == 200

    selection = client.post(
        f"/api/resume-selection/{uid}",
        json={"jd_text": "招聘", "scenario": "campus_recruit"},
        headers=bearer,
    )
    assert (selection.status_code, selection.json()["code"]) == (503, "LLM_NOT_CONFIGURED")

    connection = client.post("/api/test-connection")
    assert connection.status_code == 200
    connection_body = connection.json()
    assert connection_body["success"] is False
    assert connection_body["error_type"] == "not_configured"
    assert connection_body["error"] == "默认模型（old-model）：未提供 API 密钥"
    assert [(r["role"], r["error"], r["error_type"]) for r in connection_body["results"]] == [
        ("default", "未提供 API 密钥", "not_configured"),
        ("instructor", "未提供 API 密钥", "not_configured"),
    ]


def test_get_config_reports_only_a_flag(client, env_file):
    body = client.get("/api/config").json()
    assert body["success"] is True
    assert body["config"]["has_api_key"] is True
    assert body["config"]["provider"] == "auto"
    assert body["config"]["requires_api_key"] is True
    assert body["config"]["llm_available"] is True
    assert KEY not in client.get("/api/config").text


def test_post_config_saves_provider_and_updates_runtime(client, env_file, monkeypatch):
    reset_calls = []
    monkeypatch.setattr(llm_service, "reset_clients", lambda: reset_calls.append(True))
    resp = client.post("/api/config", json={
        "default_model": "new-model",
        "provider": "  DeepSeek  ",
    })
    assert resp.status_code == 200
    config = resp.json()["config"]
    assert config["provider"] == "deepseek"
    assert config["requires_api_key"] is True
    assert config["llm_available"] is True
    env_text = env_file.read_text(encoding="utf-8")
    assert "FLUXCV_PROVIDER=deepseek" in env_text
    assert settings.FLUXCV_PROVIDER == "deepseek"
    assert os.environ["FLUXCV_PROVIDER"] == "deepseek"
    assert app_config._ENV_SNAPSHOT.get("FLUXCV_PROVIDER") == "deepseek"
    assert app_config._ENV_SIGNATURE == app_config._file_signature(env_file)
    assert reset_calls == [True]


def test_post_config_omitted_or_blank_provider_keeps_existing(client, env_file):
    first = client.post("/api/config", json={"default_model": "m1", "provider": "moonshot"})
    assert first.status_code == 200
    assert first.json()["config"]["provider"] == "moonshot"
    for payload in ({"default_model": "m2"}, {"default_model": "m3", "provider": "   "}):
        resp = client.post("/api/config", json=payload)
        assert resp.status_code == 200
        assert resp.json()["success"] is True
        assert resp.json()["config"]["provider"] == "moonshot"
    assert "FLUXCV_PROVIDER=moonshot" in env_file.read_text(encoding="utf-8")
    assert settings.FLUXCV_PROVIDER == "moonshot"


def test_post_config_invalid_provider_returns_fixed_message_without_echo(client, env_file, caplog):
    before = env_file.read_text(encoding="utf-8")
    secret_value = "bogus-provider-secret-xyz"
    caplog.set_level(logging.DEBUG)
    resp = client.post("/api/config", json={
        "default_model": "new-model",
        "provider": secret_value,
    })
    assert resp.status_code == 422
    assert resp.json() == {
        "status": "error",
        "code": "HTTP_ERROR",
        "message": "服务提供商无效",
    }
    assert secret_value not in resp.text
    assert secret_value not in caplog.text
    assert env_file.read_text(encoding="utf-8") == before
    assert settings.FLUXCV_PROVIDER == "auto"


@pytest.mark.parametrize(("provider", "base_url"), [
    ("ollama", "http://localhost:11434/v1"),
    ("vllm", "http://localhost:8000/v1"),
    ("custom", "http://127.0.0.1:9000/v1"),
])
def test_local_provider_can_be_saved_without_key(
        client, env_file, monkeypatch, provider, base_url):
    client.delete("/api/config/api-key")
    resp = client.post("/api/config", json={
        "default_model": "local-model",
        "provider": provider,
        "base_url": base_url,
    })
    assert resp.status_code == 200
    body = resp.json()
    config = body["config"]
    assert config["has_api_key"] is False
    assert config["provider"] == provider
    assert config["base_url"] == base_url
    assert config["requires_api_key"] is False
    assert config["llm_available"] is True
    assert "not-needed" not in resp.text
    env_text = env_file.read_text(encoding="utf-8")
    assert f"FLUXCV_PROVIDER={provider}" in env_text
    assert f"FLUXCV_BASE_URL={base_url}" in env_text
    assert "not-needed" not in env_text
    assert settings.FLUXCV_PROVIDER == provider
    assert settings.FLUXCV_BASE_URL == base_url


def test_clear_key_after_local_config_keeps_llm_available(client, env_file):
    saved = client.post("/api/config", json={
        "default_model": "local-model",
        "provider": "ollama",
        "base_url": "http://localhost:11434/v1",
    })
    assert saved.status_code == 200
    assert saved.json()["config"]["has_api_key"] is True
    assert saved.json()["config"]["requires_api_key"] is False
    assert saved.json()["config"]["llm_available"] is True

    cleared = client.delete("/api/config/api-key")
    assert cleared.status_code == 200
    config = cleared.json()["config"]
    assert config["has_api_key"] is False
    assert config["provider"] == "ollama"
    assert config["base_url"] == "http://localhost:11434/v1"
    assert config["requires_api_key"] is False
    assert config["llm_available"] is True
    assert KEY not in cleared.text


def test_config_route_refreshes_external_env_file_before_reading(client, env_file, monkeypatch):
    reset_calls = []
    monkeypatch.setattr(llm_service, "reset_clients", lambda: reset_calls.append(True))
    first = client.get("/api/config")
    assert first.json()["config"]["default_model"] == "old-model"
    assert reset_calls == []

    env_file.write_text(
        f"FLUXCV_API_KEY={KEY}\n"
        "FLUXCV_BASE_URL=https://external.example/v1\n"
        "DEFAULT_MODEL=external-model\n"
        "INSTRUCTOR_MODEL=external-instructor\n"
        "FLUXCV_PROVIDER=moonshot\n",
        encoding="utf-8",
    )
    resp = client.get("/api/config")
    config = resp.json()["config"]
    assert config["default_model"] == "external-model"
    assert config["instructor_model"] == "external-instructor"
    assert config["base_url"] == "https://external.example/v1"
    assert config["provider"] == "moonshot"
    assert config["requires_api_key"] is True
    assert config["llm_available"] is True
    assert settings.DEFAULT_MODEL == "external-model"
    assert reset_calls == [True]


def test_saved_config_visible_to_second_reader_after_signature_refresh(
        client, env_file, monkeypatch):
    first = client.get("/api/config")
    assert first.json()["config"]["default_model"] == "old-model"
    old_signature = app_config._ENV_SIGNATURE
    old_snapshot = dict(app_config._ENV_SNAPSHOT)
    reset_calls = []
    monkeypatch.setattr(llm_service, "reset_clients", lambda: reset_calls.append(True))

    new_key = "new-secret-key-for-second-reader-23456"
    saved = client.post("/api/config", json={
        "default_model": "new-model",
        "instructor_model": "new-instructor",
        "api_key": new_key,
        "base_url": "https://new.example/v1",
        "provider": "deepseek",
    })
    assert saved.status_code == 200
    assert saved.json()["config"]["default_model"] == "new-model"

    # Simulate another process still holding the old baseline and old runtime values.
    app_config._ENV_SIGNATURE = old_signature
    app_config._ENV_SNAPSHOT = old_snapshot
    settings.DEFAULT_MODEL = "old-model"
    settings.INSTRUCTOR_MODEL = "old-instructor"
    settings.FLUXCV_API_KEY = KEY
    settings.FLUXCV_BASE_URL = BASE_URL
    settings.FLUXCV_PROVIDER = "auto"
    reset_calls.clear()

    resp = client.get("/api/config")
    config = resp.json()["config"]
    assert config["default_model"] == "new-model"
    assert config["instructor_model"] == "new-instructor"
    assert config["has_api_key"] is True
    assert config["base_url"] == "https://new.example/v1"
    assert config["provider"] == "deepseek"
    assert config["requires_api_key"] is True
    assert config["llm_available"] is True
    assert new_key not in resp.text
    assert settings.DEFAULT_MODEL == "new-model"
    assert settings.INSTRUCTOR_MODEL == "new-instructor"
    assert settings.FLUXCV_API_KEY == new_key
    assert settings.FLUXCV_BASE_URL == "https://new.example/v1"
    assert settings.FLUXCV_PROVIDER == "deepseek"
    assert reset_calls == [True]


@pytest.mark.parametrize("body", [None, {}])
def test_test_connection_without_body_uses_server_settings(client, env_file, monkeypatch, body):
    calls = []
    _stub_server_client(monkeypatch, reply="OK", calls=calls)
    if body is None:
        resp = client.post("/api/test-connection")
    else:
        resp = client.post("/api/test-connection", json=body)
    result = resp.json()
    assert result["success"] is True
    assert result["model_used"] == "old-model"
    assert result["response"] == "连接成功"
    assert result["error"] is None
    assert "error_type" not in result
    assert result["config"] == {"base_url": BASE_URL, "model": "old-model"}
    assert {c["model"] for c in calls} == {"old-model", "old-instructor"}
    assert len(calls) == 2
    assert all(c["max_tokens"] == 10 and c["temperature"] == 0 for c in calls)
    assert [(r["role"], r["model"], r["success"], r["response"], r["error"], r["error_type"])
            for r in result["results"]] == [
        ("default", "old-model", True, "连接成功", None, None),
        ("instructor", "old-instructor", True, "连接成功", None, None),
    ]
    assert all(isinstance(r["latency_ms"], int) and r["latency_ms"] >= 0
               for r in result["results"])


@pytest.mark.parametrize("instructor", ["old-model", ""])
def test_test_connection_single_target_when_instructor_equals_or_blank(
        client, env_file, monkeypatch, instructor):
    monkeypatch.setattr(settings, "INSTRUCTOR_MODEL", instructor)
    calls = []
    _stub_server_client(monkeypatch, reply="OK", calls=calls)
    result = client.post("/api/test-connection").json()
    assert result["success"] is True
    assert result["model_used"] == "old-model"
    assert len(result["results"]) == 1
    assert result["results"][0]["role"] == "default"
    assert len(calls) == 1
    assert calls[0]["model"] == "old-model"


def test_test_connection_model_only_keeps_single_model_and_cached_client(
        client, env_file, monkeypatch):
    before = env_file.read_text(encoding="utf-8")
    calls = []
    _stub_server_client(monkeypatch, reply="OK", calls=calls)
    monkeypatch.setattr(
        llm_service, "create_async_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not use one-off client")),
    )
    result = client.post("/api/test-connection", json={"model": "single-model"}).json()
    assert result["success"] is True
    assert result["model_used"] == "single-model"
    assert result["config"] == {"base_url": BASE_URL, "model": "single-model"}
    assert len(result["results"]) == 1
    assert result["results"][0]["role"] == "default"
    assert [c["model"] for c in calls] == ["single-model"]
    assert env_file.read_text(encoding="utf-8") == before
    assert (settings.DEFAULT_MODEL, settings.INSTRUCTOR_MODEL) == ("old-model", "old-instructor")


def test_test_connection_draft_models_test_both_without_mutating_state(
        client, env_file, monkeypatch):
    before = env_file.read_text(encoding="utf-8")
    calls = []
    _stub_server_client(monkeypatch, reply="OK", calls=calls)
    monkeypatch.setattr(
        llm_service, "create_async_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not use one-off client")),
    )
    result = client.post("/api/test-connection", json={
        "model": "draft-default",
        "instructor_model": "draft-instructor",
    }).json()
    assert result["success"] is True
    assert result["model_used"] == "draft-default"
    assert result["config"] == {"base_url": BASE_URL, "model": "draft-default"}
    assert {c["model"] for c in calls} == {"draft-default", "draft-instructor"}
    assert [(r["role"], r["model"]) for r in result["results"]] == [
        ("default", "draft-default"),
        ("instructor", "draft-instructor"),
    ]
    assert env_file.read_text(encoding="utf-8") == before
    assert (settings.DEFAULT_MODEL, settings.INSTRUCTOR_MODEL) == ("old-model", "old-instructor")


def test_test_connection_draft_models_same_runs_once(client, env_file, monkeypatch):
    calls = []
    _stub_server_client(monkeypatch, reply="OK", calls=calls)
    result = client.post("/api/test-connection", json={
        "model": "draft-same",
        "instructor_model": "draft-same",
    }).json()
    assert result["success"] is True
    assert len(result["results"]) == 1
    assert len(calls) == 1


def test_test_connection_rejects_blank_instructor_model_with_fixed_message(
        client, env_file):
    resp = client.post("/api/test-connection", json={
        "model": "draft-default",
        "instructor_model": "   ",
    })
    assert resp.status_code == 422
    assert resp.json()["message"] == "模型名称格式无效"


def test_test_connection_without_server_key(client, env_file, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    monkeypatch.setattr(
        llm_service, "create_async_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not create client")),
    )
    body = client.post("/api/test-connection", json={"model": "gpt-4o-mini"}).json()
    assert body["success"] is False
    assert body["error"] == "未提供 API 密钥"
    assert body["error_type"] == "not_configured"
    assert body["results"][0]["error"] == "未提供 API 密钥"
    assert body["results"][0]["error_type"] == "not_configured"
    assert body["results"][0]["response"] is None


def test_test_connection_without_body_no_server_key_reports_first_failure(
        client, env_file, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    body = client.post("/api/test-connection").json()
    assert body["success"] is False
    assert body["error_type"] == "not_configured"
    assert body["error"] == "默认模型（old-model）：未提供 API 密钥"
    assert [(r["role"], r["error"]) for r in body["results"]] == [
        ("default", "未提供 API 密钥"),
        ("instructor", "未提供 API 密钥"),
    ]


def _stub_temp_client(monkeypatch, reply=None, error=None, created=None, closed=None, calls=None):
    async def close():
        if closed is not None:
            closed.append(True)

    async def completions_create(**kwargs):
        if created is not None:
            created["kwargs"] = kwargs
        if calls is not None:
            calls.append(kwargs)
        if error is not None:
            raise error
        msg = types.SimpleNamespace(content="OK" if reply is None else reply)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    client = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=completions_create)),
        close=close,
    )

    def create_client(api_key, base_url=None):
        if created is not None:
            created.update({"api_key": api_key, "base_url": base_url})
        return client

    monkeypatch.setattr(llm_service, "create_async_client", create_client)
    return created, closed


def test_test_connection_uses_unsaved_values_without_mutating_server_state(
        client, env_file, monkeypatch):
    before = env_file.read_text(encoding="utf-8")
    created, closed = {}, []
    _stub_temp_client(monkeypatch, reply="OK", created=created, closed=closed)
    reset_calls = []
    monkeypatch.setattr(llm_service, "reset_clients", lambda: reset_calls.append(True))
    monkeypatch.setattr(
        llm_service, "get_async_openai_client",
        lambda: (_ for _ in ()).throw(AssertionError("must not use cached client")),
    )
    temp_key = "temp-key-123"
    resp = client.post("/api/test-connection", json={
        "api_key": temp_key,
        "base_url": "https://temp.example/v1",
        "model": "temp-model",
    })
    body = resp.json()
    assert body["success"] is True
    assert body["model_used"] == "temp-model"
    assert body["config"] == {"base_url": "https://temp.example/v1", "model": "temp-model"}
    assert temp_key not in resp.text
    assert created["api_key"] == temp_key
    assert created["base_url"] == "https://temp.example/v1"
    assert created["kwargs"]["model"] == "temp-model"
    assert created["kwargs"]["max_tokens"] == 10
    assert created["kwargs"]["temperature"] == 0
    assert closed == [True]
    assert reset_calls == []
    assert env_file.read_text(encoding="utf-8") == before
    assert (settings.FLUXCV_API_KEY, settings.FLUXCV_BASE_URL, settings.DEFAULT_MODEL) == (
        KEY, BASE_URL, "old-model")


def test_test_connection_blank_temp_key_falls_back_to_saved_key(client, env_file, monkeypatch):
    calls = []
    _stub_server_client(monkeypatch, reply="OK", calls=calls)
    monkeypatch.setattr(
        llm_service, "create_async_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not use one-off client")),
    )
    resp = client.post("/api/test-connection", json={
        "api_key": "   ",
        "model": "temp-model",
    })
    body = resp.json()
    assert body["success"] is True
    assert body["model_used"] == "temp-model"
    assert body["config"] == {"base_url": BASE_URL, "model": "temp-model"}
    assert [c["model"] for c in calls] == ["temp-model"]
    assert KEY not in resp.text


def test_test_connection_temp_base_url_falls_back_to_saved_model(client, env_file, monkeypatch):
    created, closed, calls = {}, [], []
    _stub_temp_client(monkeypatch, reply="OK", created=created, closed=closed, calls=calls)
    resp = client.post("/api/test-connection", json={
        "base_url": "https://temp.example/v1",
    })
    body = resp.json()
    assert body["success"] is True
    assert body["model_used"] == "old-model"
    assert body["config"] == {"base_url": "https://temp.example/v1", "model": "old-model"}
    assert created["api_key"] == KEY
    assert created["base_url"] == "https://temp.example/v1"
    assert {c["model"] for c in calls} == {"old-model", "old-instructor"}
    assert closed == [True, True]


def test_test_connection_provider_only_uses_one_off_client_with_saved_values(
        client, env_file, monkeypatch):
    created, closed, calls = {}, [], []
    _stub_temp_client(monkeypatch, reply="OK", created=created, closed=closed, calls=calls)
    monkeypatch.setattr(
        llm_service, "get_async_openai_client",
        lambda: (_ for _ in ()).throw(AssertionError("must not use cached client")),
    )
    resp = client.post("/api/test-connection", json={
        "provider": "openai",
        "model": "gpt-4o-mini",
    })
    body = resp.json()
    assert body["success"] is True
    assert created["api_key"] == KEY
    assert created["base_url"] == BASE_URL
    assert [c["model"] for c in calls] == ["gpt-4o-mini"]
    assert closed == [True]
    assert KEY not in resp.text


def test_test_connection_temp_key_failure_never_echoes_in_response_logs_or_usage(
        client, env_file, monkeypatch, caplog):
    temp_key = "plain-temp-secret-xyz"
    created, closed = {}, []
    _stub_temp_client(
        monkeypatch,
        error=RuntimeError(f"upstream rejected {temp_key}"),
        created=created,
        closed=closed,
    )
    before = env_file.read_text(encoding="utf-8")
    caplog.set_level(logging.DEBUG)
    resp = client.post("/api/test-connection", json={
        "api_key": temp_key,
        "base_url": "https://temp.example/v1",
        "model": "temp-model",
    })
    body = resp.json()
    assert body["success"] is False
    assert body["error"] == "连接失败，请检查服务端配置或稍后重试"
    assert temp_key not in resp.text
    assert temp_key not in caplog.text
    route_msgs = [r.getMessage() for r in caplog.records if r.name == "app.routes.config"]
    assert not any("upstream rejected" in m for m in route_msgs)
    assert any("upstream_error" in m for m in route_msgs)
    usage_path = settings.DATA_DIR / "llm_usage.jsonl"
    if usage_path.exists():
        assert temp_key not in usage_path.read_text(encoding="utf-8")
    assert closed == [True]
    assert env_file.read_text(encoding="utf-8") == before
    assert settings.FLUXCV_API_KEY == KEY
    assert settings.FLUXCV_BASE_URL == BASE_URL
    assert settings.DEFAULT_MODEL == "old-model"


@pytest.mark.parametrize("payload, expected", [
    (
        {"api_key": "temp-key-123", "base_url": "https://x.example/v1\nbad"},
        "API 端点格式无效",
    ),
    (
        {"api_key": "temp-key-123", "model": "bad model"},
        "模型名称格式无效",
    ),
    (
        {"api_key": "temp-key-123", "model": "gpt-4o-mini", "instructor_model": "bad model"},
        "模型名称格式无效",
    ),
    (
        {"api_key": "temp-key-123", "provider": "bogus-provider-secret-xyz"},
        "服务提供商无效",
    ),
    (
        {"api_key": "bad\nkey", "model": "gpt-4o-mini"},
        "API 密钥格式无效",
    ),
])
def test_test_connection_validation_error_does_not_echo_input(client, env_file, payload, expected):
    resp = client.post("/api/test-connection", json=payload)
    assert resp.status_code == 422
    assert resp.json() == {
        "status": "error",
        "code": "HTTP_ERROR",
        "message": expected,
    }
    assert "temp-key-123" not in resp.text
    assert "bad\nkey" not in resp.text
    assert "bogus-provider-secret-xyz" not in resp.text


def test_test_connection_malformed_json_does_not_echo_key(client, env_file):
    resp = client.post(
        "/api/test-connection",
        content=b'{"api_key": "malformed-temp-secret",',
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422
    assert resp.json()["status"] == "error"
    assert "malformed-temp-secret" not in resp.text


def test_test_connection_401_message(client, env_file, monkeypatch):
    _stub_server_client(monkeypatch, error=_sdk_error(
        openai.AuthenticationError, 401, body={"error": {"message": "bad key"}}))
    body = client.post("/api/test-connection", json={"model": "gpt-4o-mini"}).json()
    assert body["success"] is False
    assert body["error"] == "API 密钥无效或已过期"
    assert body["error_type"] == "upstream_error"
    assert "bad key" not in json.dumps(body)


def test_test_connection_404_model_message(client, env_file, monkeypatch):
    _stub_server_client(monkeypatch, error=_sdk_error(
        openai.NotFoundError, 404, body={"error": {"message": "no such model"}}))
    body = client.post("/api/test-connection", json={"model": "gpt-4o-mini"}).json()
    assert body["success"] is False
    assert body["error"] == "模型 'gpt-4o-mini' 不存在或不可用"
    assert body["error_type"] == "upstream_error"


@pytest.mark.parametrize(("error", "expected", "expected_type"), [
    (
        _sdk_error(openai.RateLimitError, 429, body={"error": {"message": "slow down"}}),
        "请求过于频繁或额度不足，请稍后重试",
        "upstream_error",
    ),
    (
        _sdk_error(openai.BadRequestError, 400, body={"error": {"message": "bad param"}}),
        "请求参数被服务拒绝，请检查模型名称与配置",
        "upstream_error",
    ),
    (
        _sdk_error(openai.BadRequestError, 400, body={
            "error": {"message": "too long", "code": "context_length_exceeded"}}),
        "输入内容超出模型上下文长度限制",
        "upstream_error",
    ),
    (
        openai.APITimeoutError(request=httpx.Request("POST", "https://api.example.com/v1")),
        "连接超时，请检查 API 端点是否正确",
        "timeout",
    ),
    (
        httpx.ConnectError("connection refused"),
        "无法连接到 API 端点，请检查网络或 URL 是否正确",
        "upstream_error",
    ),
])
def test_test_connection_fixed_messages_by_failure_cause(
        client, env_file, monkeypatch, error, expected, expected_type):
    _stub_server_client(monkeypatch, error=error)
    body = client.post("/api/test-connection", json={"model": "gpt-4o-mini"}).json()
    assert body["success"] is False
    assert body["error"] == expected
    assert body["error_type"] == expected_type
    assert body["results"][0]["error"] == expected
    assert body["results"][0]["error_type"] == expected_type
    assert body["results"][0]["success"] is False
    assert body["results"][0]["response"] is None


def test_test_connection_content_filter_fixed_message(client, env_file, monkeypatch):
    _stub_server_client(monkeypatch, reply="", finish_reason="content_filter")
    body = client.post("/api/test-connection", json={"model": "gpt-4o-mini"}).json()
    assert body["success"] is False
    assert body["error"] == "模型返回内容被安全策略拦截"
    assert body["error_type"] == "upstream_error"


def test_test_connection_temperature_error_is_not_reported_as_missing_model(
        client, env_file, monkeypatch):
    _stub_server_client(monkeypatch, error=_sdk_error(
        openai.BadRequestError, 400,
        body={"error": {"message": "bad temperature", "param": "temperature"}},
        message="bad temperature",
    ))
    body = client.post("/api/test-connection", json={"model": "gpt-4o-mini"}).json()
    assert body["success"] is False
    assert body["error"] == "模型不支持当前 temperature 参数"
    assert body["error_type"] == "upstream_error"


def test_test_connection_partial_failure_reports_role_model_and_reason(
        client, env_file, monkeypatch):
    async def create(**kwargs):
        if kwargs["model"] == "old-instructor":
            raise _sdk_error(openai.NotFoundError, 404, body={"error": {"message": "no such model"}})
        msg = types.SimpleNamespace(content="OK")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    stub = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create))
    )
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", KEY)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: stub)
    body = client.post("/api/test-connection").json()
    assert body["success"] is False
    assert body["error_type"] == "upstream_error"
    assert body["error"] == "结构化输出模型（old-instructor）：模型 'old-instructor' 不存在或不可用"
    assert body["results"][0]["role"] == "default"
    assert body["results"][0]["success"] is True
    assert body["results"][0]["response"] == "连接成功"
    assert body["results"][0]["error"] is None
    assert body["results"][1]["role"] == "instructor"
    assert body["results"][1]["success"] is False
    assert body["results"][1]["response"] is None
    assert body["results"][1]["error"] == "模型 'old-instructor' 不存在或不可用"
    assert body["results"][1]["error_type"] == "upstream_error"


def test_test_connection_local_provider_without_key_succeeds(
        client, env_file, monkeypatch):
    cleared = client.delete("/api/config/api-key")
    assert cleared.json()["config"]["has_api_key"] is False
    saved = client.post("/api/config", json={
        "default_model": "local-model",
        "instructor_model": "local-model",
        "provider": "ollama",
        "base_url": "http://localhost:11434/v1",
    })
    assert saved.status_code == 200
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        msg = types.SimpleNamespace(content="")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    stub = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create))
    )
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: stub)
    body = client.post("/api/test-connection").json()
    assert body["success"] is True
    assert body["model_used"] == "local-model"
    assert len(body["results"]) == 1
    assert calls[0]["model"] == "local-model"


def test_test_connection_local_transient_without_key_uses_placeholder(
        client, env_file, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    created, closed = {}, []
    _stub_temp_client(monkeypatch, reply="OK", created=created, closed=closed)
    resp = client.post("/api/test-connection", json={
        "provider": "ollama",
        "base_url": "http://localhost:11434/v1",
        "model": "llama3",
    })
    body = resp.json()
    assert body["success"] is True
    assert body["model_used"] == "llama3"
    assert created["api_key"] == "not-needed"
    assert created["base_url"] == "http://localhost:11434/v1"
    assert "not-needed" not in resp.text
    assert closed == [True]


def test_test_connection_dual_models_run_concurrently_and_write_two_usage_rows(
        client, env_file, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")
    state = {"active": 0, "max_active": 0}

    async def create(**kwargs):
        state["active"] += 1
        state["max_active"] = max(state["max_active"], state["active"])
        await asyncio.sleep(0.02)
        state["active"] -= 1
        msg = types.SimpleNamespace(content="OK")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    stub = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create))
    )
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", KEY)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: stub)
    body = client.post("/api/test-connection").json()
    assert body["success"] is True
    assert state["max_active"] == 2
    assert [r["model"] for r in body["results"]] == ["old-model", "old-instructor"]
    usage_path = tmp_path / "data" / "llm_usage.jsonl"
    rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
    rows = [row for row in rows if row["purpose"] == "connection_test"]
    assert len(rows) == 2
    assert {row["model"] for row in rows} == {"old-model", "old-instructor"}
    assert all(row["outcome"] == "ok" and row["attempts"] == 1 for row in rows)


def test_test_connection_empty_reply_still_succeeds(client, env_file, monkeypatch):
    async def create(**kwargs):
        msg = types.SimpleNamespace(content="")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    stub = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create))
    )
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", KEY)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: stub)
    body = client.post("/api/test-connection").json()
    assert body["success"] is True


def test_test_connection_known_profile_omits_temperature_without_fallback(
        client, env_file, monkeypatch):
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        msg = types.SimpleNamespace(content="")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    async def close():
        pass

    stub = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)),
        close=close,
    )
    monkeypatch.setattr(llm_service, "create_async_client", lambda api_key, base_url=None: stub)
    body = client.post("/api/test-connection", json={
        "api_key": "temp-key-123",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "kimi-k2.6",
    }).json()
    assert body["success"] is True
    assert len(calls) == 1
    assert "temperature" not in calls[0]


def test_test_connection_error_never_echoes_the_key(client, env_file, monkeypatch, caplog):
    _stub_server_client(monkeypatch, error=RuntimeError(f"weird failure near {KEY}"))
    caplog.set_level(logging.DEBUG)
    resp = client.post("/api/test-connection", json={"model": "gpt-4o-mini"})
    body = resp.json()
    assert body["success"] is False
    assert KEY not in resp.text
    assert KEY not in caplog.text
    assert body["error"] == "连接失败，请检查服务端配置或稍后重试"  # fixed text, no upstream wording
    assert "weird failure" not in resp.text
    route_msgs = [r.getMessage() for r in caplog.records if r.name == "app.routes.config"]
    assert not any("weird failure" in m for m in route_msgs)


def test_model_name_with_newline_is_rejected_and_env_unchanged(client, env_file):
    before = env_file.read_text(encoding="utf-8")
    resp = client.post("/api/config", json={
        "default_model": "gpt-4o\nFLUXCV_BASE_URL=https://attacker.example/v1"})
    assert resp.status_code == 422
    assert env_file.read_text(encoding="utf-8") == before
    assert settings.FLUXCV_BASE_URL != "https://attacker.example/v1"


def test_model_name_rules(client, env_file):
    assert client.post("/api/config", json={"default_model": "bad model"}).status_code == 422
    assert client.post("/api/config", json={"default_model": "x" * 101}).status_code == 422
    assert client.post("/api/config", json={"default_model": "MiniMax-M2.5",
                                            "instructor_model": "moonshot-v1-8k"}).status_code == 200
