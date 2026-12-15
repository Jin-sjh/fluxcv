"""
LLM usage log.

Every gateway call appends one JSON line to ``DATA_DIR/llm_usage.jsonl``.
The file only records metadata and token counts, never prompts, answers
or keys. When the response has no usage figures, tokens are estimated from
character counts and marked as estimated.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)

FILE_NAME = "llm_usage.jsonl"


def estimate_tokens(text: Optional[str]) -> int:
    """Rough estimate: one token per character. Used only when usage is missing."""
    return len(text or "")


def record(
    *,
    purpose: str,
    model: str,
    attempts: int,
    outcome: str,
    prompt_tokens: Optional[int] = None,
    completion_tokens: Optional[int] = None,
    prompt_text: Optional[str] = None,
    completion_text: Optional[str] = None,
) -> None:
    """Append one usage line. Never raises: a failed write is only logged."""
    estimated = False
    if prompt_tokens is None:
        prompt_tokens = estimate_tokens(prompt_text)
        estimated = True
    if completion_tokens is None:
        completion_tokens = estimate_tokens(completion_text)
        estimated = True
    row = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "purpose": purpose,
        "model": model,
        "attempts": attempts,
        "outcome": outcome,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "tokens_estimated": estimated,
    }
    try:
        path = settings.DATA_DIR / FILE_NAME  # read at write time
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("LLM usage record not written: %s", type(exc).__name__)


def summarize(purpose: Optional[str] = None) -> dict:
    """Totals across all lines, optionally for one purpose."""
    totals = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    path = settings.DATA_DIR / FILE_NAME
    if not path.exists():
        return totals
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if purpose and row.get("purpose") != purpose:
            continue
        totals["calls"] += 1
        totals["prompt_tokens"] += row.get("prompt_tokens") or 0
        totals["completion_tokens"] += row.get("completion_tokens") or 0
    return totals
