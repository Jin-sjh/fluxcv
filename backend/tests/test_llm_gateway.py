"""LLM gateway: retries, timeouts, failure classes, usage and redaction.

All calls are stubbed. No test reaches a real LLM service.
"""

import asyncio
import json
import logging
import types

import httpx
import openai
import pytest
from pydantic import BaseModel

import app.database as database
from app.config import settings
from app.services import llm_gateway, llm_service
from app.services.llm_gateway import GatewayError
from app.services.llm_purposes import UnknownPurposeError
from db_helpers import usage_rows

TEST_KEY = "test-key-abcdef123"


class Out(BaseModel):
    value: int


def _resp(content, usage=None, finish_reason=None, *,
          total_tokens=None, reasoning_tokens=None, cached_tokens=None):
    msg = types.SimpleNamespace(content=content)
    choice = types.SimpleNamespace(message=msg, finish_reason=finish_reason)
    u = None
    if usage is not None:
        completion_details = (
            types.SimpleNamespace(reasoning_tokens=reasoning_tokens)
            if reasoning_tokens is not None else None
        )
        prompt_details = (
            types.SimpleNamespace(cached_tokens=cached_tokens)
            if cached_tokens is not None else None
        )
        u = types.SimpleNamespace(
            prompt_tokens=usage[0],
            completion_tokens=usage[1],
            total_tokens=total_tokens,
            completion_tokens_details=completion_details,
            prompt_tokens_details=prompt_details,
        )
    return types.SimpleNamespace(choices=[choice], usage=u)


def _sdk_error(cls, status, *, headers=None, body=None, message="upstream error"):
    request = httpx.Request("POST", "https://api.example.com/v1/chat/completions")
    response = httpx.Response(status, request=request, headers=headers or {})
    return cls(message, response=response, body=body)


class FakeAsyncCompletions:
    def __init__(self, script):
        self.script = list(script)  # each item: value to return or exception to raise
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, BaseException):
            raise item
        if callable(item):
            return await item()
        return item


def _async_client(script):
    comp = FakeAsyncCompletions(script)
    return types.SimpleNamespace(chat=types.SimpleNamespace(completions=comp)), comp


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", TEST_KEY)
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")
    # Pin the OpenAI profile so these tests do not depend on the local .env file.
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "gpt-4o-mini")
    monkeypatch.setattr(settings, "INSTRUCTOR_MODEL", "gpt-4o-mini")
    pauses = []

    async def no_wait(seconds):
        pauses.append(seconds)

    monkeypatch.setattr(llm_gateway, "_pause_async", no_wait)
    monkeypatch.setattr(llm_gateway, "_pause_sync", lambda seconds: pauses.append(seconds))
    return types.SimpleNamespace(pauses=pauses, data_dir=tmp_path / "data")


def _use_async(monkeypatch, script):
    client, comp = _async_client(script)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)
    return comp


def _usage_rows(env):
    return usage_rows()


def test_not_configured_makes_no_request(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)  # real client getter raises
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("gap_fill", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "not_configured"
    assert env.pauses == []
    assert _usage_rows(env)[0]["outcome"] == "not_configured"


def test_structured_success_returns_model(env, monkeypatch):
    comp = _use_async(monkeypatch, [_resp('```json\n{"value": 7}\n```')])
    out = asyncio.run(llm_gateway.structured("gap_fill", Out, [{"role": "user", "content": "x"}]))
    assert out == Out(value=7)
    assert comp.calls[0]["model"] == settings.INSTRUCTOR_MODEL
    assert comp.calls[0]["temperature"] == 0.2


@pytest.mark.parametrize("content", ["", "not json", '{"value": "abc"}', "[1, 2]"])
def test_bad_output_is_invalid_output(env, monkeypatch, content):
    _use_async(monkeypatch, [_resp(content)] * 2)
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "invalid_output"
    assert env.pauses == [2]
    assert _usage_rows(env)[-1]["attempts"] == 2


def test_retries_follow_purpose_attempts_with_backoff(env, monkeypatch):
    comp = _use_async(monkeypatch, [RuntimeError("boom")])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "upstream_error"
    assert len(comp.calls) == 2           # resume_selection: 2 attempts
    assert env.pauses == [2]              # one pause between two attempts


def test_three_attempt_purpose_backs_off_2_then_4(env, monkeypatch):
    comp = _use_async(monkeypatch, [RuntimeError("boom")])
    with pytest.raises(GatewayError):
        asyncio.run(llm_gateway.structured("experience_structuring", Out, [{"role": "user", "content": "x"}]))
    assert len(comp.calls) == 3
    assert env.pauses == [2, 4]


def test_total_timeout_cancels_and_is_not_retried(env, monkeypatch):
    monkeypatch.setenv("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "0.05")

    async def hang():
        await asyncio.sleep(10)

    comp = _use_async(monkeypatch, [hang])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "timeout"
    assert len(comp.calls) == 1
    assert _usage_rows(env)[-1]["outcome"] == "timeout"


def test_text_passes_temperature_max_tokens_and_json_mode(env, monkeypatch):
    comp = _use_async(monkeypatch, [_resp("hello", usage=(3, 1))])
    out = asyncio.run(llm_gateway.text("connection_test", [{"role": "user", "content": "x"}],
                                       temperature=0.5, max_tokens=20, json_mode=True))
    assert out == "hello"
    kw = comp.calls[0]
    assert kw["model"] == settings.DEFAULT_MODEL
    assert kw["temperature"] == 0.5
    assert kw["max_tokens"] == 20
    assert kw["response_format"] == {"type": "json_object"}


def test_text_without_json_mode_sends_no_response_format(env, monkeypatch):
    comp = _use_async(monkeypatch, [_resp("hi")])
    asyncio.run(llm_gateway.text("connection_test", [{"role": "user", "content": "x"}]))
    assert "response_format" not in comp.calls[0]
    assert "max_tokens" not in comp.calls[0]


def test_temperature_rejection_falls_back_without_temperature(env, monkeypatch):
    error = RuntimeError("Error code: 400 - invalid temperature: only 1 is allowed for this model")
    comp = _use_async(monkeypatch, [error, _resp('{"value": 7}')])
    out = asyncio.run(llm_gateway.structured("resume_selection", Out,
                                             [{"role": "user", "content": "x"}]))
    assert out == Out(value=7)
    assert len(comp.calls) == 2
    assert comp.calls[0]["temperature"] == 0.2
    assert "temperature" not in comp.calls[1]
    assert env.pauses == []
    assert _usage_rows(env)[-1]["outcome"] == "ok"
    assert _usage_rows(env)[-1]["attempts"] == 1


def test_success_writes_usage_with_reported_tokens(env, monkeypatch):
    _use_async(monkeypatch, [_resp('{"value": 1}', usage=(11, 4))])
    asyncio.run(llm_gateway.structured("gap_fill", Out, [{"role": "user", "content": "x"}]))
    row = _usage_rows(env)[-1]
    assert (row["purpose"], row["outcome"], row["attempts"]) == ("gap_fill", "ok", 1)
    assert (row["prompt_tokens"], row["completion_tokens"]) == (11, 4)
    assert row["tokens_estimated"] is False


def test_failure_writes_usage_row(env, monkeypatch):
    _use_async(monkeypatch, [RuntimeError("x")])
    with pytest.raises(GatewayError):
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "upstream_error" and row["attempts"] == 2


def test_upstream_text_with_key_is_redacted_in_logs(env, monkeypatch, caplog):
    _use_async(monkeypatch, [RuntimeError(f"bad auth for {TEST_KEY}")])
    caplog.set_level(logging.DEBUG)
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert TEST_KEY not in caplog.text
    assert TEST_KEY not in str(e.value)
    assert e.value.detail and TEST_KEY not in e.value.detail
    assert TEST_KEY not in json.dumps(_usage_rows(env), default=str)


def test_unknown_purpose_is_rejected(env, monkeypatch):
    with pytest.raises(UnknownPurposeError):
        asyncio.run(llm_gateway.text("nope", [{"role": "user", "content": "x"}]))


def test_sdk_retries_are_disabled_on_clients(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", TEST_KEY)
    llm_service.reset_clients()
    assert llm_service.get_async_openai_client().max_retries == 0
    assert llm_service.get_sync_openai_client().max_retries == 0
    llm_service.reset_clients()


def test_transient_async_client_disables_sdk_retries():
    temp_key = "plain-temp-key-no-sk-shape"
    client = llm_service.create_async_client(temp_key, "https://temp.example/v1")
    try:
        assert client.api_key == temp_key
        assert str(client.base_url).rstrip("/") == "https://temp.example/v1"
        assert client.max_retries == 0
    finally:
        asyncio.run(client.close())


# ----- failure causes, retry decisions and Retry-After -----

@pytest.mark.parametrize(
    ("factory", "expected_cause", "expected_status"),
    [
        (
            lambda: _sdk_error(
                openai.AuthenticationError, 401,
                body={"error": {"message": "bad key"}},
            ),
            "auth_failed",
            401,
        ),
        (
            lambda: _sdk_error(
                openai.NotFoundError, 404,
                body={"error": {"message": "no such model"}},
            ),
            "model_not_found",
            404,
        ),
        (
            lambda: _sdk_error(
                openai.BadRequestError, 400,
                body={"error": {"message": "bad param"}},
            ),
            "bad_request",
            400,
        ),
    ],
)
def test_non_retryable_sdk_errors_request_once(
        env, monkeypatch, factory, expected_cause, expected_status):
    comp = _use_async(monkeypatch, [factory()])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "upstream_error"
    assert e.value.cause == expected_cause
    assert e.value.http_status == expected_status
    assert e.value.retryable is False
    assert len(comp.calls) == 1
    assert env.pauses == []
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "upstream_error" and row["attempts"] == 1


def test_retryable_sdk_server_error_retries_per_purpose(env, monkeypatch):
    error = _sdk_error(openai.InternalServerError, 500, body={"error": {"message": "boom"}})
    comp = _use_async(monkeypatch, [error])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "upstream_error"
    assert e.value.cause == "upstream_error"
    assert e.value.http_status == 500
    assert len(comp.calls) == 2
    assert env.pauses == [2]
    assert _usage_rows(env)[-1]["attempts"] == 2


def test_content_filter_is_not_retried(env, monkeypatch):
    comp = _use_async(monkeypatch, [_resp('{"value": 1}', finish_reason="content_filter")])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "upstream_error"
    assert e.value.cause == "content_filter"
    assert e.value.retryable is False
    assert len(comp.calls) == 1
    assert env.pauses == []
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "upstream_error" and row["attempts"] == 1


def test_rate_limit_waits_for_retry_after_before_next_attempt(env, monkeypatch):
    error = _sdk_error(
        openai.RateLimitError, 429,
        headers={"retry-after": "3"},
        body={"error": {"message": "slow down"}},
    )
    comp = _use_async(monkeypatch, [error, _resp('{"value": 7}')])
    out = asyncio.run(llm_gateway.structured("resume_selection", Out,
                                             [{"role": "user", "content": "x"}]))
    assert out == Out(value=7)
    assert len(comp.calls) == 2
    assert env.pauses == [3.0]
    assert _usage_rows(env)[-1]["attempts"] == 2


def test_retry_after_beyond_total_budget_ends_as_timeout(env, monkeypatch):
    monkeypatch.setenv("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "1")
    error = _sdk_error(
        openai.RateLimitError, 429,
        headers={"retry-after": "5"},
        body={"error": {"message": "slow down"}},
    )
    comp = _use_async(monkeypatch, [error])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "timeout"
    assert e.value.cause == "timeout"
    assert len(comp.calls) == 1
    assert env.pauses == []
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "timeout" and row["attempts"] == 1


def test_temperature_fallback_is_one_adapter_retry_not_gateway_attempt(env, monkeypatch):
    error = _sdk_error(
        openai.BadRequestError, 400,
        body={"error": {"message": "bad temperature", "param": "temperature"}},
        message="bad temperature",
    )
    comp = _use_async(monkeypatch, [error, _resp('{"value": 7}')])
    out = asyncio.run(llm_gateway.structured("resume_selection", Out,
                                             [{"role": "user", "content": "x"}]))
    assert out == Out(value=7)
    assert len(comp.calls) == 2
    assert "temperature" in comp.calls[0]
    assert "temperature" not in comp.calls[1]
    assert env.pauses == []
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "ok" and row["attempts"] == 1


# ----- synchronous path -----

class FakeSyncCompletions:
    def __init__(self, script):
        self.script = list(script) if isinstance(script, list) else [script]
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, BaseException):
            raise item
        return item


def _sync_client(reply):
    comp = FakeSyncCompletions(reply)
    seen = {}

    class C:
        chat = types.SimpleNamespace(completions=comp)

        def with_options(self, **kw):
            seen.update(kw)
            return self

    return C(), comp, seen


def test_text_sync_uses_purpose_timeout_and_single_attempt(env, monkeypatch):
    client, comp, seen = _sync_client(_resp("0.8", usage=(2, 1)))
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    out = llm_gateway.text_sync("connection_test", [{"role": "system", "content": "s"},
                                                   {"role": "user", "content": "u"}])
    assert out == "0.8"
    assert 0 < seen["timeout"] <= 30   # remaining share of the purpose deadline
    assert comp.calls[0]["temperature"] == 0
    assert len(comp.calls) == 1
    assert env.pauses == []


def test_text_sync_failure_is_upstream_error(env, monkeypatch):
    client, comp, _ = _sync_client(RuntimeError("down"))
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    with pytest.raises(GatewayError) as e:
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert e.value.kind == "upstream_error"


def test_text_sync_temperature_rejection_falls_back_without_temperature(env, monkeypatch):
    error = RuntimeError("Error code: 400 - invalid temperature: only 1 is allowed for this model")
    client, comp, _ = _sync_client([error, _resp("OK")])
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    out = llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert out == "OK"
    assert len(comp.calls) == 2
    assert comp.calls[0]["temperature"] == 0
    assert "temperature" not in comp.calls[1]
    assert _usage_rows(env)[-1]["attempts"] == 1


def test_sync_non_retryable_sdk_error_requests_once(env, monkeypatch):
    monkeypatch.setenv("LLM_PURPOSE_CONNECTION_TEST_MAX_ATTEMPTS", "3")
    error = _sdk_error(openai.AuthenticationError, 401, body={"error": {"message": "bad key"}})
    client, comp, _ = _sync_client([error])
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    with pytest.raises(GatewayError) as e:
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert e.value.kind == "upstream_error"
    assert e.value.cause == "auth_failed"
    assert e.value.http_status == 401
    assert len(comp.calls) == 1
    assert env.pauses == []
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "upstream_error" and row["attempts"] == 1


def test_sync_failure_detail_and_log_are_redacted(env, monkeypatch, caplog):
    client, comp, _ = _sync_client(RuntimeError(f"upstream rejected {TEST_KEY}"))
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    caplog.set_level(logging.DEBUG)
    with pytest.raises(GatewayError) as e:
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert e.value.kind == "upstream_error"
    assert e.value.detail and TEST_KEY not in e.value.detail
    assert TEST_KEY not in str(e.value)
    assert TEST_KEY not in caplog.text
    assert TEST_KEY not in json.dumps(_usage_rows(env), default=str)


# ----- connection test (task 2.2) -----

def test_check_connection_uses_connection_purpose(env, monkeypatch):
    comp = _use_async(monkeypatch, [_resp("OK")])
    out = asyncio.run(llm_gateway.check_connection([{"role": "user", "content": "ping"}]))
    assert out == "OK"
    kw = comp.calls[0]
    assert kw["temperature"] == 0 and kw["max_tokens"] == 10
    assert kw["model"] == settings.DEFAULT_MODEL
    assert len(comp.calls) == 1
    assert _usage_rows(env)[-1]["purpose"] == "connection_test"


def test_check_connection_failure_is_classified(env, monkeypatch):
    _use_async(monkeypatch, [RuntimeError("401 Unauthorized")])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.check_connection([{"role": "user", "content": "ping"}]))
    assert e.value.kind == "upstream_error"


def test_check_connection_without_key(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.check_connection([{"role": "user", "content": "ping"}]))
    assert e.value.kind == "not_configured"


def _temp_async_client(script):
    client, comp = _async_client(script)
    closed = []
    async def close():
        closed.append(True)
    client.close = close
    return client, comp, closed


def test_check_connection_transient_uses_one_off_client_and_closes(env, monkeypatch):
    temp_key = "plain-temp-secret-123"
    client, comp, closed = _temp_async_client([_resp("OK")])
    created = {}

    def create_client(api_key, base_url=None):
        created["api_key"] = api_key
        created["base_url"] = base_url
        return client

    monkeypatch.setattr(llm_service, "create_async_client", create_client)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://server.example/v1")
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "server-model")
    out = asyncio.run(llm_gateway.check_connection(
        [{"role": "user", "content": "ping"}],
        api_key=temp_key, base_url="https://temp.example/v1", model="temp-model"))
    assert out == "OK"
    assert created == {"api_key": temp_key, "base_url": "https://temp.example/v1"}
    assert comp.calls[0]["model"] == "temp-model"
    assert comp.calls[0]["temperature"] == 0 and comp.calls[0]["max_tokens"] == 10
    assert len(comp.calls) == 1
    assert closed == [True]
    row = _usage_rows(env)[-1]
    assert row["purpose"] == "connection_test" and row["model"] == "temp-model"
    assert (settings.FLUXCV_API_KEY, settings.FLUXCV_BASE_URL, settings.DEFAULT_MODEL) == (
        TEST_KEY, "https://server.example/v1", "server-model")
    assert temp_key not in json.dumps(row, default=str)


def test_check_connection_transient_key_is_redacted_and_client_closed_on_failure(env, monkeypatch, caplog):
    temp_key = "plain-temp-secret-456"
    client, comp, closed = _temp_async_client([RuntimeError(f"upstream rejected {temp_key}")])
    monkeypatch.setattr(llm_service, "create_async_client", lambda api_key, base_url=None: client)
    caplog.set_level(logging.DEBUG)
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.check_connection(
            [{"role": "user", "content": "ping"}],
            api_key=temp_key, base_url="https://temp.example/v1", model="temp-model"))
    assert e.value.kind == "upstream_error"
    assert temp_key not in e.value.detail
    assert temp_key not in caplog.text
    assert temp_key not in json.dumps(_usage_rows(env), default=str)
    assert len(comp.calls) == 1
    assert closed == [True]


def test_check_connection_model_only_uses_cached_client(env, monkeypatch):
    comp = _use_async(monkeypatch, [_resp("OK")])
    monkeypatch.setattr(
        llm_service, "create_async_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not create one-off client")),
    )
    out = asyncio.run(llm_gateway.check_connection(
        [{"role": "user", "content": "ping"}], model="other-model"))
    assert out == "OK"
    assert comp.calls[0]["model"] == "other-model"
    assert comp.calls[0]["temperature"] == 0 and comp.calls[0]["max_tokens"] == 10


def test_check_connection_provider_only_uses_one_off_client_with_saved_key(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://api.moonshot.cn/v1")
    client, comp, closed = _temp_async_client([_resp("OK")])
    created = {}

    def create_client(api_key, base_url=None):
        created["api_key"] = api_key
        created["base_url"] = base_url
        return client

    monkeypatch.setattr(llm_service, "create_async_client", create_client)
    out = asyncio.run(llm_gateway.check_connection(
        [{"role": "user", "content": "ping"}],
        provider="moonshot", model="kimi-k2.6"))
    assert out == "OK"
    assert created == {"api_key": TEST_KEY, "base_url": "https://api.moonshot.cn/v1"}
    assert comp.calls[0]["model"] == "kimi-k2.6"
    assert "temperature" not in comp.calls[0]
    assert closed == [True]
    assert TEST_KEY not in json.dumps(_usage_rows(env), default=str)


def test_check_connection_keyless_local_provider_uses_placeholder(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "http://localhost:11434/v1")
    client, comp, closed = _temp_async_client([_resp("")])
    created = {}

    def create_client(api_key, base_url=None):
        created["api_key"] = api_key
        created["base_url"] = base_url
        return client

    monkeypatch.setattr(llm_service, "create_async_client", create_client)
    out = asyncio.run(llm_gateway.check_connection(
        [{"role": "user", "content": "ping"}], provider="ollama", model="llama3"))
    assert out == ""
    assert created == {"api_key": "not-needed", "base_url": "http://localhost:11434/v1"}
    assert comp.calls[0]["model"] == "llama3"
    assert closed == [True]


def test_check_connection_keyless_loopback_detected_automatically(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    client, comp, closed = _temp_async_client([_resp("OK")])
    created = {}

    def create_client(api_key, base_url=None):
        created["api_key"] = api_key
        created["base_url"] = base_url
        return client

    monkeypatch.setattr(llm_service, "create_async_client", create_client)
    out = asyncio.run(llm_gateway.check_connection(
        [{"role": "user", "content": "ping"}],
        base_url="http://localhost:11434/v1", model="llama3"))
    assert out == "OK"
    assert created == {"api_key": "not-needed", "base_url": "http://localhost:11434/v1"}
    assert closed == [True]


def test_check_connection_transient_requires_key_without_key_does_not_create_client(
        env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setattr(
        llm_service, "create_async_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not create client")),
    )
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.check_connection(
            [{"role": "user", "content": "ping"}], provider="openai", model="gpt-4o-mini"))
    assert e.value.kind == "not_configured"
    assert e.value.cause == "not_configured"
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "not_configured"
    assert row["model"] == "gpt-4o-mini"


def test_max_attempts_override_applies_to_one_call(env, monkeypatch):
    comp = _use_async(monkeypatch, [RuntimeError("boom")])
    with pytest.raises(GatewayError):
        asyncio.run(llm_gateway.structured("resume_selection", Out,
                                           [{"role": "user", "content": "x"}], max_attempts=1))
    assert len(comp.calls) == 1
    assert env.pauses == []


# ----- task 2.6: extended usage, provider, latency, outcome reason and pricing -----

def _write_pricing(tmp_path, provider="openai", model="gpt-4o-mini",
                   input_per_1m=2.0, output_per_1m=4.0, currency="CNY"):
    path = tmp_path / "prices.json"
    path.write_text(json.dumps({
        provider: {model: {
            "input_per_1m": input_per_1m,
            "output_per_1m": output_per_1m,
            "currency": currency,
        }},
    }), encoding="utf-8")
    return path


def test_gateway_usage_row_records_full_usage_provider_latency_and_cost(
        env, monkeypatch, tmp_path):
    pricing = _write_pricing(tmp_path)
    monkeypatch.setattr(settings, "FLUXCV_PRICING_FILE", str(pricing))
    _use_async(monkeypatch, [_resp(
        "hello", usage=(100, 50), total_tokens=150, reasoning_tokens=7, cached_tokens=4,
    )])
    asyncio.run(llm_gateway.text(
        "connection_test",
        [{"role": "user", "content": "PROMPT-SECRET-123"}],
    ))
    row = _usage_rows(env)[-1]
    assert (row["prompt_tokens"], row["completion_tokens"], row["total_tokens"]) == (100, 50, 150)
    assert (row["reasoning_tokens"], row["cached_tokens"]) == (7, 4)
    assert row["tokens_estimated"] is False
    assert row["provider"] == "openai"
    assert row["outcome"] == "ok" and row["outcome_reason"] is None
    assert isinstance(row["latency_ms"], int) and row["latency_ms"] >= 0
    assert row["cost"] == round((100 * 2.0 + 50 * 4.0) / 1_000_000, 6)
    assert row["currency"] == "CNY"
    dumped = json.dumps(row, default=str)
    assert "PROMPT-SECRET-123" not in dumped and TEST_KEY not in dumped


def test_gateway_usage_row_records_failure_cause_as_outcome_reason(env, monkeypatch):
    _use_async(monkeypatch, [_sdk_error(
        openai.AuthenticationError, 401, body={"error": {"message": "bad key"}})])
    with pytest.raises(GatewayError):
        asyncio.run(llm_gateway.structured(
            "resume_selection", Out, [{"role": "user", "content": "x"}]))
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "upstream_error"
    assert row["outcome_reason"] == "auth_failed"
    assert row["provider"] == "openai"
    assert isinstance(row["latency_ms"], int) and row["latency_ms"] >= 0


def test_gateway_usage_row_timeout_has_timeout_reason(env, monkeypatch):
    monkeypatch.setenv("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "0.05")

    async def hang():
        await asyncio.sleep(10)

    _use_async(monkeypatch, [hang])
    with pytest.raises(GatewayError):
        asyncio.run(llm_gateway.structured(
            "resume_selection", Out, [{"role": "user", "content": "x"}]))
    row = _usage_rows(env)[-1]
    assert row["outcome"] == "timeout" and row["outcome_reason"] == "timeout"


def test_gateway_usage_provider_is_the_resolved_profile_id(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", "auto")
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "http://localhost:11434/v1")
    _use_async(monkeypatch, [_resp("OK")])
    asyncio.run(llm_gateway.text("connection_test", [{"role": "user", "content": "x"}]))
    row = _usage_rows(env)[-1]
    assert row["provider"] == "ollama"
    assert row["outcome_reason"] is None


def test_gateway_sync_usage_row_records_provider_latency_and_failure_reason(env, monkeypatch):
    client, comp, _ = _sync_client(_resp("0.8", usage=(2, 1)))
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    row = _usage_rows(env)[-1]
    assert row["provider"] == "openai"
    assert row["outcome"] == "ok" and row["outcome_reason"] is None
    assert isinstance(row["latency_ms"], int) and row["latency_ms"] >= 0
    assert row["total_tokens"] == 3

    error = _sdk_error(openai.AuthenticationError, 401, body={"error": {"message": "bad key"}})
    client, comp, _ = _sync_client(error)
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    with pytest.raises(GatewayError):
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    failure_row = _usage_rows(env)[-1]
    assert failure_row["outcome"] == "upstream_error"
    assert failure_row["outcome_reason"] == "auth_failed"
    assert failure_row["provider"] == "openai"


def test_gateway_usage_write_failure_does_not_break_the_call(env, monkeypatch):
    def crash(row):
        raise RuntimeError("postgresql://fluxcv:secret-pass@db.invalid/fluxcv")

    monkeypatch.setattr(database, "insert_llm_usage", crash)
    _use_async(monkeypatch, [_resp("still works")])
    out = asyncio.run(llm_gateway.text("connection_test", [{"role": "user", "content": "x"}]))
    assert out == "still works"
    assert usage_rows() == []


def test_no_business_module_builds_or_calls_a_client():
    """Only the client factory, the protocol adapter and the gateway may touch the SDK directly."""
    import re
    from pathlib import Path

    app_dir = Path(llm_gateway.__file__).resolve().parent.parent  # backend/app
    allowed = {"llm_service.py", "llm_adapter.py", "llm_gateway.py"}
    pattern = re.compile(r"\bOpenAI\(|chat\.completions|get_async_openai_client|get_sync_openai_client")
    offenders = []
    for path in app_dir.rglob("*.py"):
        if path.name in allowed:
            continue
        if pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(app_dir)))
    assert offenders == []


def test_total_timeout_includes_backoff_wait(env, monkeypatch):
    """The purpose timeout covers the pause between attempts, not only requests."""
    monkeypatch.setenv("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "0.1")

    async def long_pause(seconds):
        await asyncio.sleep(10)

    monkeypatch.setattr(llm_gateway, "_pause_async", long_pause)
    comp = _use_async(monkeypatch, [RuntimeError("boom")])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "timeout"
    assert len(comp.calls) == 1
    assert _usage_rows(env)[-1]["outcome"] == "timeout"


# ----- review fixes: deadlines, SDK timeouts, sync not-configured, overrides -----

def _sdk_timeout():
    import httpx as _h
    return openai.APITimeoutError(request=_h.Request("POST", "http://x.invalid/v1"))


def test_sdk_timeout_is_classified_as_timeout_not_upstream(env, monkeypatch):
    comp = _use_async(monkeypatch, [_sdk_timeout()])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out, [{"role": "user", "content": "x"}]))
    assert e.value.kind == "timeout"
    assert len(comp.calls) == 2            # still retried within the purpose's attempts
    assert _usage_rows(env)[-1]["outcome"] == "timeout"


def test_sync_sdk_timeout_is_classified_as_timeout(env, monkeypatch):
    client, comp, _ = _sync_client(_sdk_timeout())
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    with pytest.raises(GatewayError) as e:
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert e.value.kind == "timeout"
    assert _usage_rows(env)[-1]["outcome"] == "timeout"


def test_sync_not_configured_is_logged_as_failure_not_ok(env, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    with pytest.raises(GatewayError) as e:
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert e.value.kind == "not_configured"
    assert _usage_rows(env)[-1]["outcome"] == "not_configured"


def test_sync_deadline_covers_backoff(env, monkeypatch):
    monkeypatch.setenv("LLM_PURPOSE_CONNECTION_TEST_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("LLM_PURPOSE_CONNECTION_TEST_TIMEOUT", "1")
    client, comp, _ = _sync_client(RuntimeError("down"))
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    monkeypatch.setattr(llm_gateway, "_backoff", lambda i: 5)   # backoff longer than the deadline
    with pytest.raises(GatewayError) as e:
        llm_gateway.text_sync("connection_test", [{"role": "user", "content": "u"}])
    assert e.value.kind == "timeout"
    assert len(comp.calls) == 1            # no sleep past the deadline, no further attempt
    assert env.pauses == []


def test_override_validation_rejects_zero_attempts(env, monkeypatch):
    with pytest.raises(ValueError):
        asyncio.run(llm_gateway.structured("resume_selection", Out,
                                           [{"role": "user", "content": "x"}], max_attempts=0))
    assert _usage_rows(env) == []          # rejected before any call is started


def test_timeout_override_applies_to_one_call(env, monkeypatch):
    async def hang():
        await asyncio.sleep(10)

    monkeypatch.setattr(llm_gateway, "_pause_async", lambda s: asyncio.sleep(0))
    comp = _use_async(monkeypatch, [hang])
    with pytest.raises(GatewayError) as e:
        asyncio.run(llm_gateway.structured("resume_selection", Out,
                                           [{"role": "user", "content": "x"}], timeout=0.05))
    assert e.value.kind == "timeout" and len(comp.calls) == 1


def test_validate_all_rejects_bad_env_at_startup(monkeypatch):
    from app.services.llm_purposes import validate_all
    monkeypatch.setenv("LLM_PURPOSE_GAP_FILL_TIMEOUT", "-1")
    with pytest.raises(ValueError):
        validate_all()
    monkeypatch.delenv("LLM_PURPOSE_GAP_FILL_TIMEOUT")
    validate_all()


def test_failure_text_hides_upstream_wording():
    assert llm_gateway.failure_text(GatewayError("upstream_error", "secret sk-1")) == "AI 服务调用失败"
    assert "secret" not in llm_gateway.failure_text(GatewayError("upstream_error", "secret sk-1"))
