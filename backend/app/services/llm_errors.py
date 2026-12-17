"""LLM 统一错误模型、失败原因映射与固定文案。"""

from __future__ import annotations

from typing import Dict, Optional

KIND_NOT_CONFIGURED = "not_configured"
KIND_TIMEOUT = "timeout"
KIND_UPSTREAM = "upstream_error"
KIND_INVALID = "invalid_output"

CAUSE_NOT_CONFIGURED = "not_configured"
CAUSE_TIMEOUT = "timeout"
CAUSE_CONNECTION_ERROR = "connection_error"
CAUSE_RATE_LIMITED = "rate_limited"
CAUSE_AUTH_FAILED = "auth_failed"
CAUSE_MODEL_NOT_FOUND = "model_not_found"
CAUSE_BAD_REQUEST = "bad_request"
CAUSE_TEMPERATURE_REJECTED = "temperature_rejected"
CAUSE_CONTEXT_LENGTH = "context_length"
CAUSE_CONTENT_FILTER = "content_filter"
CAUSE_INVALID_OUTPUT = "invalid_output"
CAUSE_UPSTREAM_ERROR = "upstream_error"

CAUSE_TO_KIND: Dict[str, str] = {
    CAUSE_NOT_CONFIGURED: KIND_NOT_CONFIGURED,
    CAUSE_TIMEOUT: KIND_TIMEOUT,
    CAUSE_INVALID_OUTPUT: KIND_INVALID,
    CAUSE_CONNECTION_ERROR: KIND_UPSTREAM,
    CAUSE_RATE_LIMITED: KIND_UPSTREAM,
    CAUSE_AUTH_FAILED: KIND_UPSTREAM,
    CAUSE_MODEL_NOT_FOUND: KIND_UPSTREAM,
    CAUSE_BAD_REQUEST: KIND_UPSTREAM,
    CAUSE_TEMPERATURE_REJECTED: KIND_UPSTREAM,
    CAUSE_CONTEXT_LENGTH: KIND_UPSTREAM,
    CAUSE_CONTENT_FILTER: KIND_UPSTREAM,
    CAUSE_UPSTREAM_ERROR: KIND_UPSTREAM,
}

CAUSE_RETRYABLE: Dict[str, bool] = {
    CAUSE_NOT_CONFIGURED: False,
    CAUSE_TIMEOUT: True,
    CAUSE_CONNECTION_ERROR: True,
    CAUSE_RATE_LIMITED: True,
    CAUSE_AUTH_FAILED: False,
    CAUSE_MODEL_NOT_FOUND: False,
    CAUSE_BAD_REQUEST: False,
    CAUSE_TEMPERATURE_REJECTED: False,
    CAUSE_CONTEXT_LENGTH: False,
    CAUSE_CONTENT_FILTER: False,
    CAUSE_INVALID_OUTPUT: True,
    CAUSE_UPSTREAM_ERROR: True,
}

# 各公共失败类别的固定用户文案，不展示上游原文。
FAILURE_TEXT = {
    KIND_NOT_CONFIGURED: "未配置 API 密钥",
    KIND_TIMEOUT: "AI 调用超时",
    KIND_UPSTREAM: "AI 服务调用失败",
    KIND_INVALID: "AI 返回内容格式不正确",
}


def failure_text(exc: BaseException) -> str:
    """返回可安全展示给用户的失败文案。"""
    if isinstance(exc, GatewayError):
        return FAILURE_TEXT.get(exc.kind, "AI 调用失败")
    return str(exc)


class GatewayError(Exception):
    """分类后的 LLM 失败。``kind`` 为对外四类之一，``cause`` 为厂商无关的细分原因。"""

    def __init__(
        self,
        kind: Optional[str] = None,
        detail: str = "",
        *,
        cause: Optional[str] = None,
        retryable: Optional[bool] = None,
        retry_after: Optional[float] = None,
        http_status: Optional[int] = None,
    ):
        if cause is None:
            cause = kind if kind in CAUSE_TO_KIND else CAUSE_UPSTREAM_ERROR
        if kind is None:
            kind = CAUSE_TO_KIND.get(cause, KIND_UPSTREAM)
        super().__init__(kind)
        self.kind = kind
        self.detail = detail
        self.cause = cause
        self.retryable = (
            CAUSE_RETRYABLE.get(cause, True) if retryable is None else bool(retryable)
        )
        self.http_status = http_status
        self.retry_after = None if retry_after is None else max(0.0, float(retry_after))
