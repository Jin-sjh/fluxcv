"""
In-process background tasks for suggested updates on existing points.

Task state lives only in the current backend process (single worker). Records
never store the resume text, prompts or raw upstream errors. Terminal records
are kept for a bounded TTL and purged opportunistically.
"""

from __future__ import annotations

import asyncio
import secrets
import time
from dataclasses import dataclass
from functools import partial
from typing import Any, Callable, Dict, List, Literal, Optional

from app.exceptions import InsufficientCredits
from app.models.resume_import import (
    SuggestionFailureReason,
    SuggestionTaskCreated,
    SuggestionTaskResponse,
    SuggestedUpdate,
)
from app.modules.resume_import import service as import_service
from app.services import credits
from app.services.llm_errors import GatewayError
from app.utils import get_logger

logger = get_logger(__name__)

SUGGESTION_TASK_TTL_SECONDS = 1800
_SHUTDOWN_TIMEOUT_SECONDS = 5.0

_VALID_REASONS = {
    "not_configured",
    "timeout",
    "upstream_error",
    "invalid_output",
    "insufficient_credits",
}
_TaskStatus = Literal["pending", "running", "succeeded", "failed"]


@dataclass
class _TaskRecord:
    task_id: str
    user_id: str
    status: _TaskStatus
    created_at: float
    finished_at: Optional[float] = None
    suggested_updates: Optional[List[SuggestedUpdate]] = None
    reason: Optional[SuggestionFailureReason] = None


class SuggestionTaskManager:
    """Owns task records and background handles for the current process."""

    def __init__(
        self,
        *,
        runner: Optional[Callable[[str, str], Any]] = None,
        clock: Optional[Callable[[], float]] = None,
        ttl_seconds: float = SUGGESTION_TASK_TTL_SECONDS,
        ensure_can_call: Optional[Callable[[str], None]] = None,
    ):
        self._runner = runner
        self._clock = clock or time.monotonic
        self._ttl_seconds = ttl_seconds
        self._ensure_can_call = ensure_can_call or credits.ensure_can_call
        self._records: Dict[str, _TaskRecord] = {}
        self._handles: Dict[str, asyncio.Task] = {}
        self._closing = False

    def _runner_fn(self) -> Callable[[str, str], Any]:
        return self._runner or import_service.analyze_suggested_updates

    def _purge_expired(self) -> None:
        now = self._clock()
        expired = [
            task_id
            for task_id, rec in self._records.items()
            if rec.status in ("succeeded", "failed")
            and rec.finished_at is not None
            and now - rec.finished_at >= self._ttl_seconds
        ]
        for task_id in expired:
            self._records.pop(task_id, None)
            self._handles.pop(task_id, None)

    def create(self, user_id: str, text: str) -> SuggestionTaskCreated:
        if self._closing:
            raise RuntimeError("suggestion task manager is shutting down")
        self._purge_expired()
        self._ensure_can_call(user_id)
        task_id = secrets.token_urlsafe(16)
        self._records[task_id] = _TaskRecord(
            task_id=task_id,
            user_id=user_id,
            status="pending",
            created_at=self._clock(),
        )
        handle = asyncio.create_task(self._run(task_id, user_id, text))
        self._handles[task_id] = handle
        handle.add_done_callback(partial(self._on_done, task_id))
        return SuggestionTaskCreated(task_id=task_id)

    def get(self, user_id: str, task_id: str) -> Optional[SuggestionTaskResponse]:
        self._purge_expired()
        rec = self._records.get(task_id)
        if rec is None or rec.user_id != user_id:
            return None
        if rec.status in ("pending", "running"):
            return SuggestionTaskResponse(task_id=rec.task_id, status=rec.status)
        if rec.status == "succeeded":
            return SuggestionTaskResponse(
                task_id=rec.task_id,
                status="succeeded",
                suggested_updates=rec.suggested_updates or [],
            )
        return SuggestionTaskResponse(
            task_id=rec.task_id,
            status="failed",
            reason=rec.reason or "upstream_error",
        )

    async def _run(self, task_id: str, user_id: str, text: str) -> None:
        rec = self._records.get(task_id)
        if rec is None or rec.status != "pending":
            return
        rec.status = "running"
        try:
            updates = await self._runner_fn()(user_id, text)
        except asyncio.CancelledError:
            raise
        except GatewayError as exc:
            reason = exc.kind if exc.kind in _VALID_REASONS else "upstream_error"
            self._finish_failed(task_id, rec, reason)
            logger.warning(
                "suggestion task failed: user_id=%s task_id=%s reason=%s",
                user_id, task_id, reason,
            )
            return
        except InsufficientCredits:
            self._finish_failed(task_id, rec, "insufficient_credits")
            logger.warning(
                "suggestion task failed: user_id=%s task_id=%s reason=insufficient_credits",
                user_id, task_id,
            )
            return
        except Exception as exc:
            self._finish_failed(task_id, rec, "upstream_error")
            # 异常文本可能带入上游原文、模型名或简历原文，日志只记录异常类型。
            logger.error(
                "suggestion task failed: user_id=%s task_id=%s error_type=%s",
                user_id, task_id, type(exc).__name__,
            )
            return
        if self._records.get(task_id) is not rec or rec.status != "running":
            return
        rec.suggested_updates = list(updates or [])
        rec.status = "succeeded"
        rec.finished_at = self._clock()

    def _finish_failed(self, task_id: str, rec: _TaskRecord, reason: str) -> None:
        if self._records.get(task_id) is not rec or rec.status == "succeeded":
            return
        rec.reason = reason  # type: ignore[assignment]
        rec.status = "failed"
        rec.finished_at = self._clock()

    def _on_done(self, task_id: str, task: asyncio.Task) -> None:
        self._handles.pop(task_id, None)
        if task.cancelled():
            rec = self._records.get(task_id)
            if rec is not None and rec.status not in ("succeeded", "failed"):
                self._records.pop(task_id, None)
            return
        exc = task.exception()
        if exc is not None:
            rec = self._records.get(task_id)
            if rec is not None and rec.status not in ("succeeded", "failed"):
                self._finish_failed(task_id, rec, "upstream_error")

    async def shutdown(self) -> None:
        self._closing = True
        handles = list(self._handles.values())
        for handle in handles:
            handle.cancel()
        if handles:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*handles, return_exceptions=True),
                    timeout=_SHUTDOWN_TIMEOUT_SECONDS,
                )
            except (asyncio.TimeoutError, TimeoutError):
                pass
        self._handles.clear()
        self._records.clear()

    def clear(self) -> None:
        for handle in list(self._handles.values()):
            handle.cancel()
        self._handles.clear()
        self._records.clear()
        self._closing = False


suggestion_task_manager = SuggestionTaskManager()
