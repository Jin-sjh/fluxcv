import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace

import httpx
import openai
import pytest

from app.services.llm_adapter import (
    LLMAdapter,
    LLMRequest,
    LLMResponse,
    LLMUsage,
    OpenAICompatibleAdapter,
)
from app.services.llm_errors import (
    CAUSE_AUTH_FAILED,
    CAUSE_BAD_REQUEST,
    CAUSE_CONNECTION_ERROR,
    CAUSE_CONTENT_FILTER,
    CAUSE_CONTEXT_LENGTH,
    CAUSE_INVALID_OUTPUT,
    CAUSE_MODEL_NOT_FOUND,
    CAUSE_RATE_LIMITED,
    CAUSE_TEMPERATURE_REJECTED,
    CAUSE_TIMEOUT,
    CAUSE_UPSTREAM_ERROR,
    GatewayError,
    KIND_INVALID,
    KIND_TIMEOUT,
    KIND_UPSTREAM,
)
from app.services.llm_profiles import (
    MODEL_FIELD_MAX_COMPLETION_TOKENS,
    MODEL_FIELD_MAX_TOKENS,
    PROVIDER_CUSTOM,
    PROVIDER_MOONSHOT,
    PROVIDER_OPENAI,
    TEMPERATURE_ADJUSTABLE,
    TEMPERATURE_FIXED,
    TEMPERATURE_OMIT,
    ModelCapabilities,
    ProviderProfile,
    resolve_profile,
)

REQUEST_URL = "https://api.example.com/v1/chat/completions"


def _request() -> httpx.Request:
    return httpx.Request("POST", REQUEST_URL)


def _sdk_error(cls, status, *, body=None, headers=None, message="upstream error"):
    response = httpx.Response(status, request=_request(), headers=headers or {})
    return cls(message, response=response, body=body)


def _response(content="ok", *, finish_reason="stop", usage=None, omit_finish=False, omit_usage=False):
    choice = SimpleNamespace(message=SimpleNamespace(content=content))
    if not omit_finish:
        choice.finish_reason = finish_reason
    kwargs = {}
    if not omit_usage:
        kwargs["usage"] = usage
    return SimpleNamespace(choices=[choice], **kwargs)


class _AsyncCompletions:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class _AsyncClient:
    def __init__(self, outcomes):
        self.completions = _AsyncCompletions(outcomes)
        self.chat = SimpleNamespace(completions=self.completions)


class _SyncCompletions:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class _SyncClient:
    def __init__(self, outcomes):
        self.completions = _SyncCompletions(outcomes)
        self.chat = SimpleNamespace(completions=self.completions)
        self.timeouts = []

    def with_options(self, **kwargs):
        self.timeouts.append(kwargs)
        return self


def _async_adapter(profile: ProviderProfile, outcomes):
    client = _AsyncClient(outcomes)
    adapter = OpenAICompatibleAdapter(
        profile,
        async_client_getter=lambda: client,
        sync_client_getter=lambda: client,
    )
    return adapter, client


def _sync_adapter(profile: ProviderProfile, outcomes):
    client = _SyncClient(outcomes)
    adapter = OpenAICompatibleAdapter(
        profile,
        async_client_getter=lambda: client,
        sync_client_getter=lambda: client,
    )
    return adapter, client


def _chat(adapter, request):
    return asyncio.run(adapter.chat(request))


def test_request_and_response_shapes_have_defaults():
    request = LLMRequest(model="gpt-4o-mini", messages=[{"role": "user", "content": "hi"}])

    assert request.temperature is None
    assert request.max_tokens is None
    assert request.json_mode is False
    assert request.timeout is None

    usage = LLMUsage()
    assert usage.prompt_tokens is None
    assert usage.completion_tokens is None
    assert usage.total_tokens is None
    assert usage.reasoning_tokens is None
    assert usage.cached_tokens is None

    response = LLMResponse(content="")
    assert response.finish_reason is None
    assert isinstance(response.usage, LLMUsage)


def test_adapter_exposes_provider_and_protocol():
    adapter, _ = _async_adapter(resolve_profile(PROVIDER_OPENAI, None), [_response()])

    assert isinstance(adapter, OpenAICompatibleAdapter)
    assert LLMAdapter is not None
    assert adapter.provider == PROVIDER_OPENAI


def test_request_kwargs_follow_profile_capabilities():
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_response()],
    )

    _chat(adapter, 
        LLMRequest(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
            max_tokens=50,
            json_mode=True,
        )
    )

    kwargs = client.completions.calls[0]
    assert kwargs["model"] == "gpt-4o-mini"
    assert kwargs["messages"] == [{"role": "user", "content": "hi"}]
    assert kwargs["temperature"] == 0.2
    assert kwargs["max_tokens"] == 50
    assert kwargs["response_format"] == {"type": "json_object"}


def test_adjustable_without_request_temperature_omits_temperature():
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_response()],
    )

    _chat(adapter, 
        LLMRequest(model="gpt-4o-mini", messages=[{"role": "user", "content": "hi"}], max_tokens=None)
    )

    kwargs = client.completions.calls[0]
    assert "temperature" not in kwargs
    assert "max_tokens" not in kwargs
    assert "response_format" not in kwargs


def test_reasoning_profile_omits_temperature_and_uses_max_completion_tokens():
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_response()],
    )

    _chat(adapter, 
        LLMRequest(
            model="o3-mini",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
            max_tokens=100,
        )
    )

    kwargs = client.completions.calls[0]
    assert "temperature" not in kwargs
    assert kwargs[MODEL_FIELD_MAX_COMPLETION_TOKENS] == 100
    assert MODEL_FIELD_MAX_TOKENS not in kwargs


def test_moonshot_kimi_omits_temperature_and_unsupported_json_mode():
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_MOONSHOT, None),
        [_response()],
    )

    _chat(adapter, 
        LLMRequest(
            model="kimi-k2.6",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
            max_tokens=20,
            json_mode=True,
        )
    )

    kwargs = client.completions.calls[0]
    assert "temperature" not in kwargs
    assert kwargs["max_tokens"] == 20
    assert "response_format" not in kwargs


def test_fixed_temperature_policy_sends_profile_value():
    profile = ProviderProfile(
        id=PROVIDER_CUSTOM,
        label="fixed",
        default_base_url=None,
        requires_api_key=False,
        capabilities=ModelCapabilities(
            temperature_policy=TEMPERATURE_FIXED,
            fixed_temperature=1.0,
        ),
    )
    adapter, client = _async_adapter(profile, [_response()])

    _chat(adapter, 
        LLMRequest(
            model="some-model",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
        )
    )

    assert client.completions.calls[0]["temperature"] == 1.0


def test_sync_path_passes_remaining_timeout_through_with_options():
    adapter, client = _sync_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_response()],
    )

    text = adapter.chat_sync(
        LLMRequest(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "hi"}],
            timeout=12.5,
        )
    )

    assert text.content == "ok"
    assert client.timeouts == [{"timeout": 12.5}]
    assert client.completions.calls[0]["model"] == "gpt-4o-mini"


def test_empty_content_and_missing_finish_reason_are_normalized():
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_response(content=None, omit_finish=True, usage=None)],
    )

    result = _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    assert result.content == ""
    assert result.finish_reason is None
    assert result.usage == LLMUsage()


def test_usage_extracts_reasoning_and_cached_tokens():
    usage = SimpleNamespace(
        prompt_tokens=10,
        completion_tokens=20,
        total_tokens=30,
        prompt_tokens_details=SimpleNamespace(cached_tokens=4),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=7),
    )
    adapter, _ = _async_adapter(resolve_profile(PROVIDER_OPENAI, None), [_response(usage=usage)])

    result = _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    assert result.usage == LLMUsage(
        prompt_tokens=10,
        completion_tokens=20,
        total_tokens=30,
        reasoning_tokens=7,
        cached_tokens=4,
    )


def test_usage_accepts_mapping_shaped_details():
    usage = {
        "prompt_tokens": 3,
        "completion_tokens": 4,
        "total_tokens": 7,
        "prompt_tokens_details": {"cached_tokens": 1},
        "completion_tokens_details": {"reasoning_tokens": 2},
    }
    adapter, _ = _async_adapter(resolve_profile(PROVIDER_OPENAI, None), [_response(usage=usage)])

    result = _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    assert result.usage.reasoning_tokens == 2
    assert result.usage.cached_tokens == 1
    assert result.usage.total_tokens == 7


def test_missing_choices_is_upstream_error():
    adapter, _ = _async_adapter(resolve_profile(PROVIDER_OPENAI, None), [SimpleNamespace(choices=[])])

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    err = exc_info.value
    assert err.cause == CAUSE_UPSTREAM_ERROR
    assert err.kind == KIND_UPSTREAM
    assert err.retryable is True


def test_content_filter_finish_reason_is_classified():
    adapter, _ = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_response(finish_reason="content_filter")],
    )

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    err = exc_info.value
    assert err.cause == CAUSE_CONTENT_FILTER
    assert err.kind == KIND_UPSTREAM
    assert err.retryable is False


def test_temperature_rejection_by_sdk_param_retries_once_without_temperature():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "bad temperature", "param": "temperature"}},
        message="bad temperature",
    )
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [rejected, _response()],
    )

    result = _chat(adapter, 
        LLMRequest(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
        )
    )

    assert result.content == "ok"
    assert len(client.completions.calls) == 2
    assert client.completions.calls[0]["temperature"] == 0.2
    assert "temperature" not in client.completions.calls[1]


def test_temperature_rejection_by_sdk_code_retries_once_without_temperature():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "temperature unsupported", "code": "invalid_temperature"}},
        message="temperature unsupported",
    )
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [rejected, _response()],
    )

    result = _chat(adapter, 
        LLMRequest(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
        )
    )

    assert result.content == "ok"
    assert len(client.completions.calls) == 2
    assert "temperature" not in client.completions.calls[1]


def test_structured_bad_request_with_other_param_does_not_fall_back_to_text_probe():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "unknown model temperature-v2", "param": "model"}},
        message="unknown model temperature-v2",
    )
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [rejected],
    )

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, LLMRequest(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
        ))

    assert len(client.completions.calls) == 1
    assert exc_info.value.cause == CAUSE_BAD_REQUEST


def test_temperature_rejection_by_legacy_runtime_error_retries_once_without_temperature():
    rejected = RuntimeError("Error code: 400 - invalid temperature: only 1 is allowed for this model")
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_CUSTOM, None),
        [rejected, _response()],
    )

    result = _chat(adapter, 
        LLMRequest(
            model="unknown-model",
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.2,
        )
    )

    assert result.content == "ok"
    assert len(client.completions.calls) == 2
    assert "temperature" not in client.completions.calls[1]


def test_temperature_still_rejected_after_fallback_is_temperature_rejected():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "invalid temperature", "param": "temperature"}},
        message="invalid temperature",
    )
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [rejected, rejected],
    )

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, 
            LLMRequest(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": "hi"}],
                temperature=0.2,
            )
        )

    err = exc_info.value
    assert len(client.completions.calls) == 2
    assert err.cause == CAUSE_TEMPERATURE_REJECTED
    assert err.kind == KIND_UPSTREAM
    assert err.retryable is False
    assert err.http_status == 400


def test_temperature_rejection_when_capability_omits_temperature_does_not_retry():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "invalid temperature", "param": "temperature"}},
        message="invalid temperature",
    )
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_MOONSHOT, None),
        [rejected],
    )

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, 
            LLMRequest(model="kimi-k2.6", messages=[], temperature=0.2)
        )

    assert len(client.completions.calls) == 1
    assert exc_info.value.cause == CAUSE_TEMPERATURE_REJECTED


def test_adapter_does_not_remember_temperature_rejection_across_calls():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "bad temperature", "param": "temperature"}},
        message="bad temperature",
    )
    adapter, client = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [rejected, _response(), _response()],
    )
    request = LLMRequest(
        model="gpt-4o-mini",
        messages=[],
        temperature=0.2,
    )

    _chat(adapter, request)
    _chat(adapter, request)

    assert client.completions.calls[0]["temperature"] == 0.2
    assert "temperature" not in client.completions.calls[1]
    # 第二次调用重新开始，仍按能力档案发送 temperature。
    assert client.completions.calls[2]["temperature"] == 0.2


def _rate_limit(status=429, headers=None, body=None, message="rate limited"):
    return _sdk_error(
        openai.RateLimitError,
        status,
        headers=headers,
        body=body if body is not None else {"error": {"message": message}},
        message=message,
    )


@pytest.mark.parametrize(
    "factory, expected_cause, expected_kind, expected_retryable, expected_http",
    [
        (
            lambda: _sdk_error(openai.AuthenticationError, 401, body={"error": {"message": "bad key"}}),
            CAUSE_AUTH_FAILED,
            KIND_UPSTREAM,
            False,
            401,
        ),
        (
            lambda: _sdk_error(openai.PermissionDeniedError, 403, body={"error": {"message": "denied"}}),
            CAUSE_AUTH_FAILED,
            KIND_UPSTREAM,
            False,
            403,
        ),
        (
            lambda: _sdk_error(openai.NotFoundError, 404, body={"error": {"message": "missing model"}}),
            CAUSE_MODEL_NOT_FOUND,
            KIND_UPSTREAM,
            False,
            404,
        ),
        (
            lambda: _sdk_error(openai.BadRequestError, 400, body={"error": {"message": "bad request"}}),
            CAUSE_BAD_REQUEST,
            KIND_UPSTREAM,
            False,
            400,
        ),
        (
            lambda: _sdk_error(
                openai.BadRequestError,
                400,
                body={"error": {"message": "too long", "code": "context_length_exceeded"}},
            ),
            CAUSE_CONTEXT_LENGTH,
            KIND_UPSTREAM,
            False,
            400,
        ),
        (
            lambda: _sdk_error(openai.UnprocessableEntityError, 422, body={"error": {"message": "invalid"}}),
            CAUSE_BAD_REQUEST,
            KIND_UPSTREAM,
            False,
            422,
        ),
        (
            lambda: _rate_limit(headers={"retry-after": "2.5"}),
            CAUSE_RATE_LIMITED,
            KIND_UPSTREAM,
            True,
            429,
        ),
        (
            lambda: _rate_limit(
                body={"error": {"message": "quota", "code": "insufficient_quota"}}
            ),
            CAUSE_RATE_LIMITED,
            KIND_UPSTREAM,
            False,
            429,
        ),
        (
            lambda: _sdk_error(openai.InternalServerError, 500, body={"error": {"message": "boom"}}),
            CAUSE_UPSTREAM_ERROR,
            KIND_UPSTREAM,
            True,
            500,
        ),
        (
            lambda: _sdk_error(openai.APIStatusError, 418, body={"error": {"message": "teapot"}}),
            CAUSE_BAD_REQUEST,
            KIND_UPSTREAM,
            False,
            418,
        ),
        (
            lambda: openai.APITimeoutError(request=_request()),
            CAUSE_TIMEOUT,
            KIND_TIMEOUT,
            True,
            None,
        ),
        (
            lambda: openai.APIConnectionError(request=_request()),
            CAUSE_CONNECTION_ERROR,
            KIND_UPSTREAM,
            True,
            None,
        ),
        (
            lambda: httpx.TimeoutException("timeout"),
            CAUSE_TIMEOUT,
            KIND_TIMEOUT,
            True,
            None,
        ),
        (
            lambda: httpx.ConnectError("connect failed"),
            CAUSE_CONNECTION_ERROR,
            KIND_UPSTREAM,
            True,
            None,
        ),
        (
            lambda: openai.ContentFilterFinishReasonError(),
            CAUSE_CONTENT_FILTER,
            KIND_UPSTREAM,
            False,
            None,
        ),
        (
            lambda: openai.LengthFinishReasonError(completion=SimpleNamespace(choices=[], usage=None)),
            CAUSE_INVALID_OUTPUT,
            KIND_INVALID,
            True,
            None,
        ),
        (
            lambda: RuntimeError("boom"),
            CAUSE_UPSTREAM_ERROR,
            KIND_UPSTREAM,
            True,
            None,
        ),
    ],
)
def test_sdk_and_unknown_exceptions_map_to_unified_error(
    factory, expected_cause, expected_kind, expected_retryable, expected_http
):
    adapter, _ = _async_adapter(resolve_profile(PROVIDER_OPENAI, None), [factory()])

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    err = exc_info.value
    assert err.cause == expected_cause
    assert err.kind == expected_kind
    assert err.retryable is expected_retryable
    assert err.http_status == expected_http


def test_rate_limit_parses_retry_after_seconds():
    adapter, _ = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_rate_limit(headers={"retry-after": "2.5"})],
    )

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    assert exc_info.value.retry_after == 2.5


def test_rate_limit_parses_retry_after_http_date():
    future = datetime.now(timezone.utc) + timedelta(seconds=30)
    adapter, _ = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_rate_limit(headers={"retry-after": format_datetime(future, usegmt=True)})],
    )

    with pytest.raises(GatewayError) as exc_info:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    retry_after = exc_info.value.retry_after
    assert retry_after is not None
    assert 20 <= retry_after <= 31


def test_rate_limit_ignores_unparseable_or_negative_retry_after():
    adapter, _ = _async_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [
            _rate_limit(headers={"retry-after": "soon"}),
            _rate_limit(headers={"retry-after": "-5"}),
        ],
    )

    with pytest.raises(GatewayError) as first:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))
    with pytest.raises(GatewayError) as second:
        _chat(adapter, LLMRequest(model="gpt-4o-mini", messages=[]))

    assert first.value.retry_after is None
    assert second.value.retry_after == 0.0


def test_sync_path_maps_sdk_error_and_falls_back_temperature():
    rejected = _sdk_error(
        openai.BadRequestError,
        400,
        body={"error": {"message": "bad temperature", "param": "temperature"}},
        message="bad temperature",
    )
    adapter, client = _sync_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [rejected, _response()],
    )

    result = adapter.chat_sync(
        LLMRequest(model="gpt-4o-mini", messages=[], temperature=0.2, timeout=5)
    )

    assert result.content == "ok"
    assert len(client.completions.calls) == 2
    assert "temperature" not in client.completions.calls[1]


def test_sync_path_maps_auth_error_without_call_retry():
    adapter, client = _sync_adapter(
        resolve_profile(PROVIDER_OPENAI, None),
        [_sdk_error(openai.AuthenticationError, 401, body={"error": {"message": "bad key"}})],
    )

    with pytest.raises(GatewayError) as exc_info:
        adapter.chat_sync(LLMRequest(model="gpt-4o-mini", messages=[]))

    assert len(client.completions.calls) == 1
    assert exc_info.value.cause == CAUSE_AUTH_FAILED
    assert exc_info.value.retryable is False
