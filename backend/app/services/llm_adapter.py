"""OpenAI 兼容协议适配器：请求构造、响应归一化与异常映射。"""

from __future__ import annotations

import email.utils
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Mapping, Optional, Protocol, Sequence, runtime_checkable

import httpx
import openai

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
)
from app.services.llm_profiles import (
    TEMPERATURE_FIXED,
    TEMPERATURE_OMIT,
    ModelCapabilities,
    ProviderProfile,
    resolve_capabilities,
)

_CONTEXT_LENGTH_CODES = frozenset(
    {"context_length_exceeded", "context_length", "max_tokens_exceeded", "prompt_too_long"}
)
_TEMPERATURE_CODES = frozenset(
    {"invalid_temperature", "temperature_not_supported", "unsupported_temperature", "temperature"}
)


@dataclass(frozen=True)
class LLMRequest:
    model: str
    messages: Sequence[Dict[str, Any]]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    json_mode: bool = False
    timeout: Optional[float] = None


@dataclass
class LLMUsage:
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    reasoning_tokens: Optional[int] = None
    cached_tokens: Optional[int] = None


@dataclass
class LLMResponse:
    content: str
    finish_reason: Optional[str] = None
    usage: LLMUsage = field(default_factory=LLMUsage)


@runtime_checkable
class LLMAdapter(Protocol):
    provider: str

    async def chat(self, request: LLMRequest) -> LLMResponse: ...

    def chat_sync(self, request: LLMRequest) -> LLMResponse: ...


def _field(obj: Any, key: str) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _as_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _build_request_kwargs(request: LLMRequest, capabilities: ModelCapabilities) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "model": request.model,
        "messages": request.messages,
    }
    policy = capabilities.temperature_policy
    if policy == TEMPERATURE_OMIT:
        pass
    elif policy == TEMPERATURE_FIXED:
        if capabilities.fixed_temperature is not None:
            kwargs["temperature"] = capabilities.fixed_temperature
    elif request.temperature is not None:
        kwargs["temperature"] = request.temperature

    if request.max_tokens is not None:
        kwargs[capabilities.token_limit_field] = request.max_tokens

    if request.json_mode and capabilities.supports_json_object:
        kwargs["response_format"] = {"type": "json_object"}

    return kwargs


def _without_temperature(kwargs: Dict[str, Any]) -> Dict[str, Any]:
    return {key: value for key, value in kwargs.items() if key != "temperature"}


def _status_code(exc: BaseException) -> Optional[int]:
    status = getattr(exc, "status_code", None)
    return status if isinstance(status, int) else None


def _body_error_dict(exc: BaseException) -> Dict[str, Any]:
    body = getattr(exc, "body", None)
    if not isinstance(body, dict):
        return {}
    error = body.get("error")
    return error if isinstance(error, dict) else {}


def _error_code(exc: BaseException) -> Optional[str]:
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        return code
    for candidate in (
        _body_error_dict(exc).get("code"),
        getattr(exc, "body", {}).get("code") if isinstance(getattr(exc, "body", None), dict) else None,
    ):
        if isinstance(candidate, str) and candidate:
            return candidate
    return None


def _error_param(exc: BaseException) -> Optional[str]:
    param = getattr(exc, "param", None)
    if isinstance(param, str) and param:
        return param
    body = getattr(exc, "body", None)
    candidates = [_body_error_dict(exc).get("param")]
    if isinstance(body, dict):
        candidates.append(body.get("param"))
    for candidate in candidates:
        if isinstance(candidate, str) and candidate:
            return candidate
    return None


def _error_message_text(exc: BaseException) -> str:
    parts = [str(exc)]
    message = _body_error_dict(exc).get("message")
    if isinstance(message, str):
        parts.append(message)
    return " ".join(parts).lower()


def _is_temperature_rejection(exc: BaseException) -> bool:
    if isinstance(exc, openai.BadRequestError):
        param = _error_param(exc)
        code = (_error_code(exc) or "").lower()
        if param == "temperature" or code in _TEMPERATURE_CODES or "temperature" in code:
            return True
        if param is not None or code:
            return False
        return "temperature" in _error_message_text(exc)
    if isinstance(exc, (openai.APIError, httpx.HTTPError)):
        return False
    return "temperature" in str(exc).lower()


def _is_context_length(exc: BaseException) -> bool:
    code = (_error_code(exc) or "").lower()
    return code in _CONTEXT_LENGTH_CODES or "context_length" in code


def _is_insufficient_quota(exc: BaseException) -> bool:
    code = (_error_code(exc) or "").lower()
    if code in {"insufficient_quota", "quota_exceeded"}:
        return True
    error_type = _body_error_dict(exc).get("type")
    return isinstance(error_type, str) and "insufficient_quota" in error_type.lower()


def _parse_retry_after(value: Any) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        parsed = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return max(0.0, (parsed - datetime.now(timezone.utc)).total_seconds())


def _rate_limit_retry_after(exc: BaseException) -> Optional[float]:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    try:
        value = headers.get("retry-after")
    except Exception:
        return None
    return _parse_retry_after(value)


def _detail(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _map_exception(exc: BaseException) -> GatewayError:
    if isinstance(exc, GatewayError):
        return exc
    detail = _detail(exc)
    status = _status_code(exc)

    if _is_temperature_rejection(exc):
        return GatewayError(
            cause=CAUSE_TEMPERATURE_REJECTED,
            detail=detail,
            http_status=status,
        )
    if isinstance(exc, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return GatewayError(cause=CAUSE_AUTH_FAILED, detail=detail, http_status=status)
    if isinstance(exc, openai.NotFoundError):
        return GatewayError(cause=CAUSE_MODEL_NOT_FOUND, detail=detail, http_status=status or 404)
    if isinstance(exc, openai.RateLimitError):
        return GatewayError(
            cause=CAUSE_RATE_LIMITED,
            detail=detail,
            http_status=status or 429,
            retry_after=_rate_limit_retry_after(exc),
            retryable=not _is_insufficient_quota(exc),
        )
    if isinstance(exc, openai.BadRequestError):
        cause = CAUSE_CONTEXT_LENGTH if _is_context_length(exc) else CAUSE_BAD_REQUEST
        return GatewayError(cause=cause, detail=detail, http_status=status or 400)
    if isinstance(exc, openai.UnprocessableEntityError):
        return GatewayError(cause=CAUSE_BAD_REQUEST, detail=detail, http_status=status or 422)
    if isinstance(exc, (openai.APITimeoutError, httpx.TimeoutException)):
        return GatewayError(cause=CAUSE_TIMEOUT, detail=detail)
    if isinstance(exc, (openai.APIConnectionError, httpx.TransportError)):
        return GatewayError(cause=CAUSE_CONNECTION_ERROR, detail=detail)
    if isinstance(exc, openai.InternalServerError):
        return GatewayError(cause=CAUSE_UPSTREAM_ERROR, detail=detail, http_status=status or 500)
    if isinstance(exc, openai.ContentFilterFinishReasonError):
        return GatewayError(cause=CAUSE_CONTENT_FILTER, detail=detail)
    if isinstance(exc, openai.LengthFinishReasonError):
        return GatewayError(cause=CAUSE_INVALID_OUTPUT, detail=detail)
    if isinstance(exc, openai.APIStatusError):
        cause = CAUSE_UPSTREAM_ERROR if (status or 0) >= 500 else CAUSE_BAD_REQUEST
        return GatewayError(cause=cause, detail=detail, http_status=status)
    if isinstance(exc, openai.APIError):
        return GatewayError(cause=CAUSE_UPSTREAM_ERROR, detail=detail, http_status=status)
    return GatewayError(cause=CAUSE_UPSTREAM_ERROR, detail=detail, http_status=status)


def _extract_usage(usage: Any) -> LLMUsage:
    if usage is None:
        return LLMUsage()
    completion_details = _field(usage, "completion_tokens_details")
    prompt_details = _field(usage, "prompt_tokens_details")
    return LLMUsage(
        prompt_tokens=_as_int(_field(usage, "prompt_tokens")),
        completion_tokens=_as_int(_field(usage, "completion_tokens")),
        total_tokens=_as_int(_field(usage, "total_tokens")),
        reasoning_tokens=(
            _as_int(_field(completion_details, "reasoning_tokens"))
            if completion_details is not None
            else None
        ),
        cached_tokens=(
            _as_int(_field(prompt_details, "cached_tokens"))
            if prompt_details is not None
            else None
        ),
    )


def _normalize_response(response: Any) -> LLMResponse:
    choices = getattr(response, "choices", None)
    if not choices:
        raise GatewayError(cause=CAUSE_UPSTREAM_ERROR, detail="Response has no choices")
    choice = choices[0]
    message = getattr(choice, "message", None)
    if message is None:
        raise GatewayError(cause=CAUSE_UPSTREAM_ERROR, detail="Response has no message")
    raw_content = getattr(message, "content", None)
    if raw_content is None:
        content = ""
    elif isinstance(raw_content, str):
        content = raw_content
    else:
        content = str(raw_content)
    finish_reason = getattr(choice, "finish_reason", None)
    if finish_reason == "content_filter":
        raise GatewayError(cause=CAUSE_CONTENT_FILTER, detail="finish_reason=content_filter")
    return LLMResponse(
        content=content,
        finish_reason=finish_reason,
        usage=_extract_usage(getattr(response, "usage", None)),
    )


class OpenAICompatibleAdapter:
    """基于 OpenAI SDK 客户端的协议适配器；客户端由调用方提供。"""

    def __init__(
        self,
        profile: ProviderProfile,
        *,
        async_client_getter: Callable[[], Any],
        sync_client_getter: Optional[Callable[[], Any]] = None,
    ):
        self.profile = profile
        self.provider = profile.id
        self._async_client_getter = async_client_getter
        self._sync_client_getter = sync_client_getter

    def _kwargs_for(self, request: LLMRequest) -> Dict[str, Any]:
        capabilities = resolve_capabilities(self.profile, request.model)
        return _build_request_kwargs(request, capabilities)

    async def chat(self, request: LLMRequest) -> LLMResponse:
        client = self._async_client_getter()
        kwargs = self._kwargs_for(request)
        create = client.chat.completions.create
        try:
            raw = await create(**kwargs)
        except Exception as exc:
            if "temperature" in kwargs and _is_temperature_rejection(exc):
                try:
                    raw = await create(**_without_temperature(kwargs))
                except Exception as fallback_exc:
                    raise _map_exception(fallback_exc) from fallback_exc
            else:
                raise _map_exception(exc) from exc
        return _normalize_response(raw)

    def chat_sync(self, request: LLMRequest) -> LLMResponse:
        if self._sync_client_getter is None:
            raise RuntimeError("sync client getter is not configured")
        client = self._sync_client_getter()
        if request.timeout is not None:
            with_options = getattr(client, "with_options", None)
            if callable(with_options):
                client = with_options(timeout=request.timeout)
        kwargs = self._kwargs_for(request)
        create = client.chat.completions.create
        try:
            raw = create(**kwargs)
        except Exception as exc:
            if "temperature" in kwargs and _is_temperature_rejection(exc):
                try:
                    raw = create(**_without_temperature(kwargs))
                except Exception as fallback_exc:
                    raise _map_exception(fallback_exc) from fallback_exc
            else:
                raise _map_exception(exc) from exc
        return _normalize_response(raw)
