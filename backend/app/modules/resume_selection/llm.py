"""
LLM 调用封装。

- 业务代码只经 call_llm 调 LLM，测试在这一层打桩；
- 每次调用有总超时（含重试和等待），最多 2 次尝试；
- 任何失败都包装成 ResumeSelectionException：未配置 Key 是 503，其余是 502；
  details 只给失败类别，上游的原始错误文本只写日志，不返回给调用方。
"""

import asyncio
import logging
from typing import List, Type, TypeVar

from pydantic import BaseModel

from app.config import settings
from app.exceptions import LLMException, ResumeSelectionException
from app.services import llm_gateway
from app.services.llm_gateway import GatewayError

logger = logging.getLogger(__name__)

CALL_TIMEOUT_SECONDS = 45
MAX_ATTEMPTS = 2

T = TypeVar("T", bound=BaseModel)

_INVALID_OUTPUT_HINTS = ("validation error", "Failed to parse JSON", "Empty response", "must be a mapping")


def _failed(reason: str) -> ResumeSelectionException:
    return ResumeSelectionException(
        message=f"The LLM call failed ({reason})",
        code="LLM_FAILED", status_code=502, details={"reason": reason},
    )


def _not_configured() -> ResumeSelectionException:
    return ResumeSelectionException(
        message="The LLM is not configured: set FLUXCV_API_KEY",
        code="LLM_NOT_CONFIGURED", status_code=503,
    )


def _classify(exc: Exception) -> ResumeSelectionException:
    original = ""
    if isinstance(exc, LLMException):
        original = str(exc.details.get("original_error", "")) + " " + exc.message
    else:
        original = str(exc)
    if any(hint in original for hint in _INVALID_OUTPUT_HINTS):
        return _failed("invalid_output")
    return _failed("upstream_error")


async def create_instructor_response_async(response_model, messages, max_retries, purpose):
    """Structured call through the gateway; ``max_retries`` is the attempt limit."""
    return await llm_gateway.structured(
        purpose, response_model, messages, max_attempts=max_retries)


async def call_llm(response_model: Type[T], messages: List[dict],
                   max_retries: int = MAX_ATTEMPTS, timeout: float = CALL_TIMEOUT_SECONDS,
                   purpose: str = "resume_selection") -> T:
    if not settings.FLUXCV_API_KEY:
        raise _not_configured()
    try:
        return await asyncio.wait_for(
            create_instructor_response_async(
                response_model=response_model, messages=messages,
                max_retries=max_retries, purpose=purpose),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        logger.error("LLM call timed out after %ss", timeout)
        raise _failed("timeout")
    except ResumeSelectionException:
        raise
    except GatewayError as exc:
        if exc.kind == "not_configured":
            raise _not_configured()
        logger.error("LLM call failed: %s", exc.kind)
        raise _failed(exc.kind)
    except Exception as exc:  # the original text goes to the log only
        logger.error("LLM call failed: %s", exc)
        raise _classify(exc)
