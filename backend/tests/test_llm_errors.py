import pytest

from app.services import llm_gateway
from app.services.llm_errors import (
    CAUSE_AUTH_FAILED,
    CAUSE_BAD_REQUEST,
    CAUSE_CONNECTION_ERROR,
    CAUSE_CONTENT_FILTER,
    CAUSE_CONTEXT_LENGTH,
    CAUSE_INVALID_OUTPUT,
    CAUSE_MODEL_NOT_FOUND,
    CAUSE_NOT_CONFIGURED,
    CAUSE_RATE_LIMITED,
    CAUSE_RETRYABLE,
    CAUSE_TEMPERATURE_REJECTED,
    CAUSE_TIMEOUT,
    CAUSE_TO_KIND,
    CAUSE_UPSTREAM_ERROR,
    FAILURE_TEXT,
    GatewayError,
    KIND_INVALID,
    KIND_NOT_CONFIGURED,
    KIND_TIMEOUT,
    KIND_UPSTREAM,
    failure_text,
)

ALL_CAUSES = (
    CAUSE_NOT_CONFIGURED,
    CAUSE_TIMEOUT,
    CAUSE_CONNECTION_ERROR,
    CAUSE_RATE_LIMITED,
    CAUSE_AUTH_FAILED,
    CAUSE_MODEL_NOT_FOUND,
    CAUSE_BAD_REQUEST,
    CAUSE_TEMPERATURE_REJECTED,
    CAUSE_CONTEXT_LENGTH,
    CAUSE_CONTENT_FILTER,
    CAUSE_INVALID_OUTPUT,
    CAUSE_UPSTREAM_ERROR,
)


def test_old_constructor_and_gateway_reexports_are_compatible():
    err = GatewayError(KIND_UPSTREAM, "secret sk-1")

    assert err.kind == KIND_UPSTREAM
    assert err.detail == "secret sk-1"
    assert err.cause == CAUSE_UPSTREAM_ERROR
    assert err.retryable is True
    assert err.http_status is None
    assert err.retry_after is None
    assert llm_gateway.GatewayError is GatewayError
    assert llm_gateway.failure_text(err) == "AI 服务调用失败"
    assert llm_gateway.KIND_NOT_CONFIGURED == KIND_NOT_CONFIGURED
    assert llm_gateway.KIND_TIMEOUT == KIND_TIMEOUT
    assert llm_gateway.KIND_UPSTREAM == KIND_UPSTREAM
    assert llm_gateway.KIND_INVALID == KIND_INVALID


@pytest.mark.parametrize(
    "cause, expected_kind",
    [
        (CAUSE_NOT_CONFIGURED, KIND_NOT_CONFIGURED),
        (CAUSE_TIMEOUT, KIND_TIMEOUT),
        (CAUSE_INVALID_OUTPUT, KIND_INVALID),
        (CAUSE_CONNECTION_ERROR, KIND_UPSTREAM),
        (CAUSE_RATE_LIMITED, KIND_UPSTREAM),
        (CAUSE_AUTH_FAILED, KIND_UPSTREAM),
        (CAUSE_MODEL_NOT_FOUND, KIND_UPSTREAM),
        (CAUSE_BAD_REQUEST, KIND_UPSTREAM),
        (CAUSE_TEMPERATURE_REJECTED, KIND_UPSTREAM),
        (CAUSE_CONTEXT_LENGTH, KIND_UPSTREAM),
        (CAUSE_CONTENT_FILTER, KIND_UPSTREAM),
        (CAUSE_UPSTREAM_ERROR, KIND_UPSTREAM),
    ],
)
def test_cause_derives_public_kind(cause, expected_kind):
    err = GatewayError(cause=cause)

    assert err.kind == expected_kind
    assert err.cause == cause


@pytest.mark.parametrize(
    "cause, expected_retryable",
    [
        (CAUSE_NOT_CONFIGURED, False),
        (CAUSE_TIMEOUT, True),
        (CAUSE_CONNECTION_ERROR, True),
        (CAUSE_RATE_LIMITED, True),
        (CAUSE_AUTH_FAILED, False),
        (CAUSE_MODEL_NOT_FOUND, False),
        (CAUSE_BAD_REQUEST, False),
        (CAUSE_TEMPERATURE_REJECTED, False),
        (CAUSE_CONTEXT_LENGTH, False),
        (CAUSE_CONTENT_FILTER, False),
        (CAUSE_INVALID_OUTPUT, True),
        (CAUSE_UPSTREAM_ERROR, True),
    ],
)
def test_retryable_is_derived_from_cause(cause, expected_retryable):
    assert GatewayError(cause=cause).retryable is expected_retryable
    assert CAUSE_RETRYABLE[cause] is expected_retryable


def test_explicit_retryable_overrides_cause_default():
    assert GatewayError(cause=CAUSE_RATE_LIMITED, retryable=False).retryable is False
    assert GatewayError(cause=CAUSE_AUTH_FAILED, retryable=True).retryable is True


def test_old_constructor_derives_cause_from_known_kind():
    assert GatewayError(KIND_NOT_CONFIGURED).cause == CAUSE_NOT_CONFIGURED
    assert GatewayError(KIND_TIMEOUT).cause == CAUSE_TIMEOUT
    assert GatewayError(KIND_INVALID).cause == CAUSE_INVALID_OUTPUT
    assert GatewayError(KIND_NOT_CONFIGURED).retryable is False


def test_unknown_kind_falls_back_to_upstream_cause():
    err = GatewayError("some_new_kind", "detail")

    assert err.kind == "some_new_kind"
    assert err.cause == CAUSE_UPSTREAM_ERROR
    assert err.retryable is True


def test_http_status_and_retry_after_are_recorded_and_retry_after_is_non_negative():
    err = GatewayError(
        cause=CAUSE_RATE_LIMITED,
        detail="429",
        http_status=429,
        retry_after=3.5,
    )

    assert err.http_status == 429
    assert err.retry_after == 3.5
    assert GatewayError(cause=CAUSE_RATE_LIMITED, retry_after=-2).retry_after == 0.0
    assert GatewayError(cause=CAUSE_AUTH_FAILED, http_status=401).retry_after is None


def test_maps_and_failure_text_cover_all_causes_and_kinds():
    assert set(CAUSE_TO_KIND) == set(ALL_CAUSES)
    assert set(CAUSE_RETRYABLE) == set(ALL_CAUSES)
    assert set(FAILURE_TEXT) == {
        KIND_NOT_CONFIGURED,
        KIND_TIMEOUT,
        KIND_UPSTREAM,
        KIND_INVALID,
    }


@pytest.mark.parametrize(
    "kind, expected",
    [
        (KIND_NOT_CONFIGURED, "未配置 API 密钥"),
        (KIND_TIMEOUT, "AI 调用超时"),
        (KIND_UPSTREAM, "AI 服务调用失败"),
        (KIND_INVALID, "AI 返回内容格式不正确"),
    ],
)
def test_failure_text_hides_upstream_wording(kind, expected):
    detail = "secret sk-1 upstream body"
    text = failure_text(GatewayError(kind, detail))

    assert text == expected
    assert "secret" not in text


def test_failure_text_for_fine_cause_uses_public_kind_text():
    err = GatewayError(cause=CAUSE_AUTH_FAILED, detail="401 invalid key sk-1")

    assert failure_text(err) == "AI 服务调用失败"
    assert "401" not in failure_text(err)
    assert "sk-1" not in failure_text(err)


def test_failure_text_unknown_kind_uses_generic_text():
    assert failure_text(GatewayError("unknown_kind")) == "AI 调用失败"
