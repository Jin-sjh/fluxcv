"""
LLM gateway: the only way business code calls a language model.

Every call names a purpose (see ``llm_purposes``). The gateway resolves the
provider profile, delegates protocol details to the adapter, applies the
purpose's total timeout and attempt limit, retries only retryable failure
causes (honouring ``Retry-After`` within the total budget), logs with secrets
redacted, and appends one usage line per call. The API key is only read from
server settings.

Clients are looked up on ``llm_service`` at call time, so tests can stub
them there.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Callable, Iterable, List, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

import app.config as app_config
from app.config import settings
from app.exceptions import LLMException
from app.services import credits, llm_service
from app.services.llm_adapter import LLMRequest, OpenAICompatibleAdapter
from app.services.llm_errors import (
    FAILURE_TEXT,
    GatewayError,
    KIND_INVALID,
    KIND_NOT_CONFIGURED,
    KIND_TIMEOUT,
    KIND_UPSTREAM,
    failure_text,
)
from app.services.llm_profiles import (
    API_KEY_PLACEHOLDER,
    PROVIDER_AUTO,
    ProviderProfile,
    resolve_profile,
    resolve_requires_api_key,
)
from app.services.llm_purposes import Purpose, get_purpose, with_overrides
from app.services.llm_redact import redact
from app.services.llm_usage import build_row, record as record_usage
from app.utils import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

BACKOFF_SECONDS = (2, 4)

# Active business purposes that consume credits when called with a user_id.
BILLABLE_PURPOSES = {
    "resume_selection",
    "gap_fill",
    "experience_structuring",
    "resume_import",
    "resume_import_suggestions",
}


def _admit(purpose_name: str, user_id: Optional[str]) -> None:
    """Check credit balance before any upstream request for billable calls."""
    if user_id and purpose_name in BILLABLE_PURPOSES:
        credits.ensure_can_call(user_id)


async def _pause_async(seconds: float) -> None:
    await asyncio.sleep(seconds)


def _pause_sync(seconds: float) -> None:
    time.sleep(seconds)


def _backoff(attempt_index: int) -> float:
    """Seconds to wait after failed attempt ``attempt_index`` (0-based)."""
    return BACKOFF_SECONDS[min(attempt_index, len(BACKOFF_SECONDS) - 1)]


def _sync_config() -> None:
    """Pick up .env changes made by other processes at the start of each call."""
    if app_config.refresh_settings_from_env_file():
        llm_service.reset_clients()


def _async_client():
    """The client, or not_configured. The client getter owns the key check."""
    try:
        return llm_service.get_async_openai_client()
    except LLMException as exc:
        raise GatewayError(KIND_NOT_CONFIGURED) from exc


def _sync_client():
    try:
        return llm_service.get_sync_openai_client()
    except LLMException as exc:
        raise GatewayError(KIND_NOT_CONFIGURED) from exc


def _profile_for(base_url: Optional[str] = None) -> ProviderProfile:
    provider = getattr(settings, "FLUXCV_PROVIDER", None) or PROVIDER_AUTO
    return resolve_profile(provider, base_url or settings.FLUXCV_BASE_URL)


def _async_adapter(profile: ProviderProfile,
                   async_client: Any = None) -> OpenAICompatibleAdapter:
    def getter():
        return async_client if async_client is not None else _async_client()

    return OpenAICompatibleAdapter(profile, async_client_getter=getter)


def _sync_adapter(profile: ProviderProfile) -> OpenAICompatibleAdapter:
    return OpenAICompatibleAdapter(
        profile,
        async_client_getter=_async_client,
        sync_client_getter=_sync_client,
    )


def _redact_error(exc: GatewayError,
                  extra_secrets: Iterable[str] = ()) -> GatewayError:
    if not exc.detail:
        return exc
    detail = redact(exc.detail, extra_secrets=extra_secrets)
    if detail == exc.detail:
        return exc
    return GatewayError(
        exc.kind,
        detail,
        cause=exc.cause,
        retryable=exc.retryable,
        retry_after=exc.retry_after,
        http_status=exc.http_status,
    )


def _model_name(purpose: Purpose) -> str:
    if purpose.model == "instructor":
        return settings.INSTRUCTOR_MODEL
    return settings.DEFAULT_MODEL


def _messages_text(messages: List[dict]) -> str:
    return "\n".join(str(m.get("content", "")) for m in messages)


def _log_failure(purpose: str, attempt: int, exc: BaseException,
                 extra_secrets: Iterable[str] = ()) -> None:
    if isinstance(exc, GatewayError) and exc.detail:
        text = f"{type(exc).__name__} ({exc.cause}): {exc.detail}"
    else:
        text = f"{type(exc).__name__}: {exc}"
    logger.warning("LLM %s attempt %d failed: %s", purpose, attempt,
                   redact(text, extra_secrets=extra_secrets))


class _Call:
    """Mutable state for one gateway call, used to write the usage line."""

    def __init__(self, purpose: Purpose, messages: List[dict],
                 model: Optional[str] = None,
                 user_id: Optional[str] = None):
        self.purpose = purpose
        self.model = model or _model_name(purpose)
        self.user_id = user_id
        self.prompt_text = _messages_text(messages)
        self.attempts = 0
        self.prompt_tokens: Optional[int] = None
        self.completion_tokens: Optional[int] = None
        self.total_tokens: Optional[int] = None
        self.reasoning_tokens: Optional[int] = None
        self.cached_tokens: Optional[int] = None
        self.completion_text = ""
        self.provider: Optional[str] = None
        self.started = time.perf_counter()

    def take_usage(self, response: Any) -> None:
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        self.prompt_tokens = getattr(usage, "prompt_tokens", None)
        self.completion_tokens = getattr(usage, "completion_tokens", None)
        self.total_tokens = getattr(usage, "total_tokens", None)
        self.reasoning_tokens = getattr(usage, "reasoning_tokens", None)
        self.cached_tokens = getattr(usage, "cached_tokens", None)

    def finish(self, outcome: str, outcome_reason: Optional[str] = None) -> None:
        latency_ms = max(0, int(round((time.perf_counter() - self.started) * 1000)))
        billable = (
            outcome == "ok"
            and bool(self.user_id)
            and self.purpose.name in BILLABLE_PURPOSES
        )
        if billable:
            try:
                row = build_row(
                    purpose=self.purpose.name,
                    model=self.model,
                    attempts=self.attempts,
                    outcome=outcome,
                    prompt_tokens=self.prompt_tokens,
                    completion_tokens=self.completion_tokens,
                    total_tokens=self.total_tokens,
                    reasoning_tokens=self.reasoning_tokens,
                    cached_tokens=self.cached_tokens,
                    latency_ms=latency_ms,
                    provider=self.provider,
                    outcome_reason=outcome_reason,
                    prompt_text=self.prompt_text,
                    completion_text=self.completion_text,
                )
                credits.record_usage_and_charge(
                    user_id=self.user_id, usage_row=row
                )
            except Exception as exc:
                logger.warning(
                    "LLM credit/usage record not written: %s",
                    type(exc).__name__,
                )
            return
        record_usage(
            purpose=self.purpose.name,
            model=self.model,
            attempts=self.attempts,
            outcome=outcome,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
            total_tokens=self.total_tokens,
            reasoning_tokens=self.reasoning_tokens,
            cached_tokens=self.cached_tokens,
            latency_ms=latency_ms,
            provider=self.provider,
            outcome_reason=outcome_reason,
            prompt_text=self.prompt_text,
            completion_text=self.completion_text,
        )


def _parse_structured(content: str, response_model: Type[T]) -> T:
    if not content:
        raise GatewayError(KIND_INVALID)
    try:
        data = json.loads(llm_service.extract_json_from_content(content))
        return response_model(**data)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise GatewayError(KIND_INVALID) from exc


def _wait_for_attempt(attempt_index: int, err: Optional[GatewayError]) -> float:
    if err is not None and err.retry_after is not None:
        return err.retry_after
    return _backoff(attempt_index)


async def _run_async(name: str, messages: List[dict], parse: Callable[[str], Any],
                     temperature, max_tokens, json_mode: bool,
                     max_attempts: Optional[int] = None, timeout: Optional[float] = None,
                     *, model_override: Optional[str] = None,
                     async_client: Any = None,
                     extra_secrets: Iterable[str] = (),
                     profile: Optional[ProviderProfile] = None,
                     user_id: Optional[str] = None):
    _sync_config()
    purpose = with_overrides(get_purpose(name), max_attempts=max_attempts, timeout=timeout)
    _admit(purpose.name, user_id)
    resolved_profile = profile or _profile_for()
    call = _Call(purpose, messages, model=model_override, user_id=user_id)
    call.provider = resolved_profile.id
    outcome = "ok"
    outcome_reason: Optional[str] = None
    adapter = _async_adapter(resolved_profile, async_client)
    request_temperature = purpose.temperature if temperature is None else temperature

    async def attempts_loop():
        last: Optional[GatewayError] = None
        deadline = time.monotonic() + purpose.timeout
        for i in range(purpose.max_attempts):
            call.attempts = i + 1
            try:
                request = LLMRequest(
                    model=call.model,
                    messages=messages,
                    temperature=request_temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
                response = await adapter.chat(request)
                call.take_usage(response)
                call.completion_text = response.content
                return parse(response.content)
            except GatewayError as exc:
                err = _redact_error(exc, extra_secrets)
                _log_failure(name, i + 1, err, extra_secrets)
                if not err.retryable:
                    raise err
                last = err
            except Exception as exc:  # defensive fallback: unexpected non-SDK error
                detail = redact(f"{type(exc).__name__}: {exc}",
                                extra_secrets=extra_secrets)
                err = GatewayError(KIND_UPSTREAM, detail)
                _log_failure(name, i + 1, exc, extra_secrets)
                last = err
            if i < purpose.max_attempts - 1:
                wait = _wait_for_attempt(i, last)
                if time.monotonic() + wait >= deadline:
                    raise GatewayError(KIND_TIMEOUT)
                await _pause_async(wait)
        raise last

    try:
        # The purpose timeout is the total budget: attempts, SDK waits and backoff.
        return await asyncio.wait_for(attempts_loop(), timeout=purpose.timeout)
    except asyncio.TimeoutError as exc:
        outcome = KIND_TIMEOUT
        outcome_reason = KIND_TIMEOUT
        raise GatewayError(KIND_TIMEOUT) from exc
    except GatewayError as exc:
        outcome = exc.kind
        outcome_reason = exc.cause
        raise
    except asyncio.CancelledError:
        outcome = "cancelled"
        outcome_reason = "cancelled"
        raise
    finally:
        call.finish(outcome, outcome_reason)


async def structured(name: str, response_model: Type[T], messages: List[dict], *,
                     temperature: Optional[float] = None,
                     max_tokens: Optional[int] = None,
                     max_attempts: Optional[int] = None,
                     timeout: Optional[float] = None,
                     user_id: Optional[str] = None) -> T:
    """Structured (JSON) output parsed into ``response_model``.

    ``max_attempts`` and ``timeout`` override the purpose for this call only.
    """
    return await _run_async(
        name, messages,
        parse=lambda content: _parse_structured(content, response_model),
        temperature=temperature, max_tokens=max_tokens, json_mode=False,
        max_attempts=max_attempts, timeout=timeout,
        user_id=user_id,
    )


async def text(name: str, messages: List[dict], *, temperature: Optional[float] = None,
               max_tokens: Optional[int] = None, json_mode: bool = False,
               user_id: Optional[str] = None) -> str:
    """Plain-text reply. An empty reply is returned as ``""``; callers decide."""
    return await _run_async(
        name, messages, parse=lambda content: content,
        temperature=temperature, max_tokens=max_tokens, json_mode=json_mode,
        user_id=user_id,
    )


def text_sync(name: str, messages: List[dict], *, temperature: Optional[float] = None,
              json_mode: bool = False, user_id: Optional[str] = None) -> str:
    """Synchronous plain-text reply, for synchronous call chains.

    The purpose timeout is a deadline shared by all attempts and backoff waits.
    """
    _sync_config()
    purpose = get_purpose(name)
    _admit(purpose.name, user_id)
    resolved_profile = _profile_for()
    call = _Call(purpose, messages, user_id=user_id)
    call.provider = resolved_profile.id
    outcome = "ok"
    outcome_reason: Optional[str] = None
    deadline = time.monotonic() + purpose.timeout
    adapter = _sync_adapter(resolved_profile)
    request_temperature = purpose.temperature if temperature is None else temperature
    try:
        last: Optional[GatewayError] = None
        for i in range(purpose.max_attempts):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise GatewayError(KIND_TIMEOUT)
            call.attempts = i + 1
            try:
                request = LLMRequest(
                    model=call.model,
                    messages=messages,
                    temperature=request_temperature,
                    max_tokens=None,
                    json_mode=json_mode,
                    timeout=remaining,
                )
                response = adapter.chat_sync(request)
                call.take_usage(response)
                call.completion_text = response.content
                return response.content
            except GatewayError as exc:
                err = _redact_error(exc)
                _log_failure(name, i + 1, err)
                if not err.retryable:
                    raise err
                last = err
            except Exception as exc:  # defensive fallback: unexpected non-SDK error
                detail = redact(f"{type(exc).__name__}: {exc}")
                err = GatewayError(KIND_UPSTREAM, detail)
                _log_failure(name, i + 1, exc)
                last = err
            if i < purpose.max_attempts - 1:
                wait = _wait_for_attempt(i, last)
                if time.monotonic() + wait >= deadline:
                    raise GatewayError(KIND_TIMEOUT)
                _pause_sync(wait)
        raise last
    except GatewayError as exc:
        outcome = exc.kind
        outcome_reason = exc.cause
        raise
    finally:
        call.finish(outcome, outcome_reason)


async def check_connection(messages: List[dict], *, api_key: Optional[str] = None,
                           base_url: Optional[str] = None,
                           provider: Optional[str] = None,
                           model: Optional[str] = None) -> str:
    """Connection test using the ``connection_test`` purpose (30 s, 1 attempt, temperature 0).

    Without an explicit ``api_key``, ``base_url`` or ``provider`` this uses the
    cached server client (``model`` may still override the model name). With
    any of those overrides it resolves the profile/key from the effective
    values, builds a one-off client, redacts the effective key as an extra
    secret and closes the client in ``finally``. Keyless local providers use
    the placeholder key and need no saved key.
    """
    _sync_config()
    if api_key is None and base_url is None and provider is None:
        return await _run_async(
            "connection_test", messages, parse=lambda content: content,
            temperature=None, max_tokens=10, json_mode=False,
            model_override=model, profile=_profile_for(),
        )

    effective_base_url = base_url or settings.FLUXCV_BASE_URL
    effective_provider = (
        provider or getattr(settings, "FLUXCV_PROVIDER", None) or PROVIDER_AUTO
    )
    profile = resolve_profile(effective_provider, effective_base_url)
    effective_model = model or settings.DEFAULT_MODEL
    effective_key = api_key or settings.FLUXCV_API_KEY
    if resolve_requires_api_key(profile, effective_base_url) and not effective_key:
        call = _Call(get_purpose("connection_test"), messages, model=effective_model)
        call.provider = profile.id
        call.finish(KIND_NOT_CONFIGURED, KIND_NOT_CONFIGURED)
        raise GatewayError(KIND_NOT_CONFIGURED)

    resolved_key = effective_key or profile.api_key_placeholder or API_KEY_PLACEHOLDER
    client = llm_service.create_async_client(resolved_key, effective_base_url)
    try:
        return await _run_async(
            "connection_test", messages, parse=lambda content: content,
            temperature=None, max_tokens=10, json_mode=False,
            model_override=effective_model, async_client=client,
            extra_secrets=(effective_key,) if effective_key else (),
            profile=profile,
        )
    finally:
        await client.close()
