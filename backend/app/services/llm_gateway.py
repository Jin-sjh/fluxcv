"""
LLM gateway: the only way business code calls a language model.

Every call names a purpose (see ``llm_purposes``). The gateway applies the
purpose's total timeout and attempt limit, classifies failures into four
kinds (``not_configured``, ``timeout``, ``upstream_error``,
``invalid_output``), logs with secrets redacted, and appends one usage line
per call. The API key is only read from server settings.

Clients are looked up on ``llm_service`` at call time, so tests can stub
them there.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Callable, Iterable, List, Optional, Type, TypeVar

import httpx
import openai
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.exceptions import LLMException
from app.services import llm_service
from app.services.llm_errors import (
    FAILURE_TEXT,
    GatewayError,
    KIND_INVALID,
    KIND_NOT_CONFIGURED,
    KIND_TIMEOUT,
    KIND_UPSTREAM,
    failure_text,
)
from app.services.llm_purposes import Purpose, get_purpose, with_overrides
from app.services.llm_redact import redact
from app.services.llm_usage import record as record_usage
from app.utils import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

BACKOFF_SECONDS = (2, 4)

# SDK-level timeouts; these are classified as ``timeout``, not ``upstream_error``.
_TIMEOUT_ERRORS = (openai.APITimeoutError, httpx.TimeoutException)


async def _pause_async(seconds: float) -> None:
    await asyncio.sleep(seconds)


def _pause_sync(seconds: float) -> None:
    time.sleep(seconds)


def _backoff(attempt_index: int) -> float:
    """Seconds to wait after failed attempt ``attempt_index`` (0-based)."""
    return BACKOFF_SECONDS[min(attempt_index, len(BACKOFF_SECONDS) - 1)]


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


def _model_name(purpose: Purpose) -> str:
    if purpose.model == "instructor":
        return settings.INSTRUCTOR_MODEL
    return settings.DEFAULT_MODEL


def _messages_text(messages: List[dict]) -> str:
    return "\n".join(str(m.get("content", "")) for m in messages)


def _log_failure(purpose: str, attempt: int, exc: BaseException,
                 extra_secrets: Iterable[str] = ()) -> None:
    logger.warning("LLM %s attempt %d failed: %s", purpose, attempt,
                   redact(f"{type(exc).__name__}: {exc}", extra_secrets=extra_secrets))


class _Call:
    """Mutable state for one gateway call, used to write the usage line."""

    def __init__(self, purpose: Purpose, messages: List[dict],
                 model: Optional[str] = None):
        self.purpose = purpose
        self.model = model or _model_name(purpose)
        self.prompt_text = _messages_text(messages)
        self.attempts = 0
        self.prompt_tokens: Optional[int] = None
        self.completion_tokens: Optional[int] = None
        self.completion_text = ""

    def take_usage(self, response: Any) -> None:
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        self.prompt_tokens = getattr(usage, "prompt_tokens", None)
        self.completion_tokens = getattr(usage, "completion_tokens", None)

    def finish(self, outcome: str) -> None:
        record_usage(
            purpose=self.purpose.name,
            model=self.model,
            attempts=self.attempts,
            outcome=outcome,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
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


def _request_kwargs(purpose: Purpose, model: str, messages: List[dict],
                    temperature: Optional[float], max_tokens: Optional[int],
                    json_mode: bool) -> dict:
    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": purpose.temperature if temperature is None else temperature,
    }
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    return kwargs


def _without_temperature(kwargs: dict) -> dict:
    return {k: v for k, v in kwargs.items() if k != "temperature"}


async def _create_async_with_fallback(client, kwargs: dict):
    """Call the model, retrying once without temperature if the model rejects it.

    Some models only accept temperature=1 (e.g. kimi-k2.6); omitting the
    parameter lets the provider apply its own default.
    """
    try:
        return await client.chat.completions.create(**kwargs)
    except Exception as exc:
        if "temperature" not in str(exc).lower():
            raise
        return await client.chat.completions.create(**_without_temperature(kwargs))


def _create_sync_with_fallback(client, kwargs: dict):
    try:
        return client.chat.completions.create(**kwargs)
    except Exception as exc:
        if "temperature" not in str(exc).lower():
            raise
        return client.chat.completions.create(**_without_temperature(kwargs))


async def _run_async(name: str, messages: List[dict], parse: Callable[[str], Any],
                     temperature, max_tokens, json_mode: bool,
                     max_attempts: Optional[int] = None, timeout: Optional[float] = None,
                     *, model_override: Optional[str] = None,
                     async_client: Any = None,
                     extra_secrets: Iterable[str] = ()):
    purpose = with_overrides(get_purpose(name), max_attempts=max_attempts, timeout=timeout)
    call = _Call(purpose, messages, model=model_override)
    outcome = "ok"

    async def attempts_loop():
        last: Optional[GatewayError] = None
        for i in range(purpose.max_attempts):
            call.attempts = i + 1
            try:
                client = async_client if async_client is not None else _async_client()
                kwargs = _request_kwargs(purpose, call.model, messages, temperature,
                                         max_tokens, json_mode)
                response = await _create_async_with_fallback(client, kwargs)
                call.take_usage(response)
                content = response.choices[0].message.content or ""
                call.completion_text = content
                return parse(content)
            except GatewayError as exc:
                if exc.kind == KIND_NOT_CONFIGURED:
                    raise  # no point retrying without a key
                if exc.detail:
                    last = GatewayError(exc.kind, redact(exc.detail, extra_secrets=extra_secrets))
                else:
                    last = exc
                _log_failure(name, i + 1, last, extra_secrets)
            except _TIMEOUT_ERRORS as exc:
                last = GatewayError(KIND_TIMEOUT)
                _log_failure(name, i + 1, exc, extra_secrets)
            except Exception as exc:  # SDK or transport failure
                last = GatewayError(KIND_UPSTREAM, redact(
                    f"{type(exc).__name__}: {exc}", extra_secrets=extra_secrets))
                _log_failure(name, i + 1, exc, extra_secrets)
            if i < purpose.max_attempts - 1:
                await _pause_async(_backoff(i))
        raise last

    try:
        # The purpose timeout is the total budget: attempts, SDK waits and backoff.
        return await asyncio.wait_for(attempts_loop(), timeout=purpose.timeout)
    except asyncio.TimeoutError as exc:
        outcome = KIND_TIMEOUT
        raise GatewayError(KIND_TIMEOUT) from exc
    except GatewayError as exc:
        outcome = exc.kind
        raise
    except asyncio.CancelledError:
        outcome = "cancelled"
        raise
    finally:
        call.finish(outcome)


async def structured(name: str, response_model: Type[T], messages: List[dict], *,
                     temperature: Optional[float] = None,
                     max_tokens: Optional[int] = None,
                     max_attempts: Optional[int] = None,
                     timeout: Optional[float] = None) -> T:
    """Structured (JSON) output parsed into ``response_model``.

    ``max_attempts`` and ``timeout`` override the purpose for this call only.
    """
    return await _run_async(
        name, messages,
        parse=lambda content: _parse_structured(content, response_model),
        temperature=temperature, max_tokens=max_tokens, json_mode=False,
        max_attempts=max_attempts, timeout=timeout,
    )


async def text(name: str, messages: List[dict], *, temperature: Optional[float] = None,
               max_tokens: Optional[int] = None, json_mode: bool = False) -> str:
    """Plain-text reply. An empty reply is returned as ``""``; callers decide."""
    return await _run_async(
        name, messages, parse=lambda content: content,
        temperature=temperature, max_tokens=max_tokens, json_mode=json_mode,
    )


def text_sync(name: str, messages: List[dict], *, temperature: Optional[float] = None,
              json_mode: bool = False) -> str:
    """Synchronous plain-text reply, for synchronous call chains.

    The purpose timeout is a deadline shared by all attempts and backoff waits.
    """
    purpose = get_purpose(name)
    call = _Call(purpose, messages)
    outcome = "ok"
    deadline = time.monotonic() + purpose.timeout
    try:
        last: Optional[GatewayError] = None
        for i in range(purpose.max_attempts):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise GatewayError(KIND_TIMEOUT)
            call.attempts = i + 1
            try:
                client = _sync_client().with_options(timeout=remaining)
                kwargs = _request_kwargs(purpose, call.model, messages, temperature, None, json_mode)
                response = _create_sync_with_fallback(client, kwargs)
                call.take_usage(response)
                content = response.choices[0].message.content or ""
                call.completion_text = content
                return content
            except GatewayError as exc:
                if exc.kind == KIND_NOT_CONFIGURED:
                    raise
                last = exc
                _log_failure(name, i + 1, exc)
            except _TIMEOUT_ERRORS as exc:
                last = GatewayError(KIND_TIMEOUT)
                _log_failure(name, i + 1, exc)
            except Exception as exc:
                last = GatewayError(KIND_UPSTREAM, redact(f"{type(exc).__name__}: {exc}"))
                _log_failure(name, i + 1, exc)
            if i < purpose.max_attempts - 1:
                wait = _backoff(i)
                if time.monotonic() + wait >= deadline:
                    raise GatewayError(KIND_TIMEOUT)
                _pause_sync(wait)
        raise last
    except GatewayError as exc:
        outcome = exc.kind
        raise
    finally:
        call.finish(outcome)


async def check_connection(messages: List[dict], *, api_key: Optional[str] = None,
                           base_url: Optional[str] = None,
                           model: Optional[str] = None) -> str:
    """Connection test using the ``connection_test`` purpose (30 s, 1 attempt, temperature 0).

    Without overrides this uses the cached server client. With any override it
    builds a one-off client from the effective values, redacts the effective
    key as an extra secret and closes the client in ``finally``.
    """
    if api_key is None and base_url is None and model is None:
        return await text("connection_test", messages, max_tokens=10)

    effective_key = api_key or settings.FLUXCV_API_KEY
    effective_base_url = base_url or settings.FLUXCV_BASE_URL
    effective_model = model or settings.DEFAULT_MODEL
    if not effective_key:
        return await _run_async(
            "connection_test", messages, parse=lambda content: content,
            temperature=None, max_tokens=10, json_mode=False,
            model_override=effective_model,
        )

    client = llm_service.create_async_client(effective_key, effective_base_url)
    try:
        return await _run_async(
            "connection_test", messages, parse=lambda content: content,
            temperature=None, max_tokens=10, json_mode=False,
            model_override=effective_model, async_client=client,
            extra_secrets=(effective_key,),
        )
    finally:
        await client.close()
