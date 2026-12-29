"""
LLM 调用封装。

- 业务代码只经 call_llm 调 LLM，测试在这一层打桩；
- 每次调用有总超时（含重试和等待），最多 2 次尝试；
- 任何失败都包装成 ResumeSelectionException：未配置可用 LLM 是 503，其余是 502；
  details 只给失败类别，上游的原始错误文本只写日志，不返回给调用方。
"""

import logging
from typing import List, Optional, Type, TypeVar

from pydantic import BaseModel

from app.exceptions import FluxCVException, ResumeSelectionException
from app.services import llm_gateway
from app.services import llm_redact
from app.services.llm_gateway import GatewayError

logger = logging.getLogger(__name__)

CALL_TIMEOUT_SECONDS = 45
MAX_ATTEMPTS = 2

T = TypeVar("T", bound=BaseModel)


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


async def create_instructor_response_async(response_model, messages, max_retries, purpose, timeout,
                                           user_id: Optional[str] = None):
    """Structured call through the gateway; the timeout is the total budget."""
    return await llm_gateway.structured(
        purpose, response_model, messages, max_attempts=max_retries, timeout=timeout,
        user_id=user_id)


async def call_llm(response_model: Type[T], messages: List[dict],
                   max_retries: int = MAX_ATTEMPTS, timeout: float = CALL_TIMEOUT_SECONDS,
                   purpose: str = "resume_selection",
                   user_id: Optional[str] = None) -> T:
    try:
        # The gateway owns the timeout, so a timed-out call is recorded as "timeout".
        return await create_instructor_response_async(
            response_model=response_model, messages=messages,
            max_retries=max_retries, purpose=purpose, timeout=timeout,
            user_id=user_id)
    except ResumeSelectionException:
        raise
    except FluxCVException:
        raise
    except GatewayError as exc:
        if exc.kind == "not_configured":
            raise _not_configured()
        logger.error("LLM call failed: %s", exc.kind)
        raise _failed(exc.kind)
    except Exception as exc:  # the original text goes to the log only, redacted
        logger.error("LLM call failed: %s", llm_redact.redact(str(exc)))
        raise _failed("upstream_error")
