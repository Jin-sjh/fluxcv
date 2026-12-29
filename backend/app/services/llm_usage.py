"""
LLM usage events.

Every gateway call inserts one row into the PostgreSQL ``llm_usage_events``
table. Rows only record metadata and token counts, never prompts, answers
or keys. When the response has no usage figures, tokens are estimated from
character counts and marked as estimated.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import app.config as app_config
import app.database as database
from app.config import settings

logger = logging.getLogger(__name__)

_PRICING_FILE_NAME = "llm-pricing.json"

_PRICING_CACHE: Dict[Tuple[str, Optional[int], Optional[int]], Optional[Dict[str, Any]]] = {}


def estimate_tokens(text: Optional[str]) -> int:
    """Rough estimate: one token per character. Used only when usage is missing."""
    return len(text or "")


def _pricing_path() -> Path:
    configured = getattr(settings, "FLUXCV_PRICING_FILE", None)
    if isinstance(configured, str) and configured.strip():
        return Path(configured.strip())
    env_path = getattr(app_config, "ENV_PATH", None)
    if env_path is not None:
        return Path(env_path).parent / _PRICING_FILE_NAME
    return Path(_PRICING_FILE_NAME)


def _pricing_signature(path: Path) -> Tuple[str, Optional[int], Optional[int]]:
    try:
        stat = path.stat()
    except OSError:
        return (str(path), None, None)
    return (str(path), stat.st_mtime_ns, stat.st_size)


def _read_pricing_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_pricing_table(path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Load the local pricing table, cached by (path, mtime_ns, size)."""
    pricing_path = path or _pricing_path()
    signature = _pricing_signature(pricing_path)
    if signature in _PRICING_CACHE:
        return _PRICING_CACHE[signature]
    data = _read_pricing_json(pricing_path)
    if not isinstance(data, dict):
        data = None
    _PRICING_CACHE[signature] = data
    return data


def _rate(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def resolve_pricing(
    provider: Optional[str], model: Optional[str]
) -> Optional[Tuple[float, float, Optional[str]]]:
    """Exact (provider, model) lookup: (input_per_1m, output_per_1m, currency)."""
    if not provider or not model:
        return None
    table = load_pricing_table()
    if not table:
        return None
    provider_entry = table.get(provider)
    if not isinstance(provider_entry, dict):
        return None
    model_entry = provider_entry.get(model)
    if not isinstance(model_entry, dict):
        return None
    input_rate = _rate(model_entry.get("input_per_1m"))
    output_rate = _rate(model_entry.get("output_per_1m"))
    if input_rate is None or output_rate is None:
        return None
    currency = model_entry.get("currency")
    if not isinstance(currency, str):
        currency = None
    return input_rate, output_rate, currency


def estimate_cost(
    provider: Optional[str],
    model: Optional[str],
    prompt_tokens: int,
    completion_tokens: int,
) -> Tuple[Optional[float], Optional[str]]:
    """Cost estimate from the local pricing table; (None, None) when unknown."""
    pricing = resolve_pricing(provider, model)
    if pricing is None:
        return None, None
    input_rate, output_rate, currency = pricing
    cost = (prompt_tokens * input_rate + completion_tokens * output_rate) / 1_000_000
    return round(cost, 6), currency


def build_row(
    *,
    purpose: str,
    model: str,
    attempts: int,
    outcome: str,
    prompt_tokens: Optional[int] = None,
    completion_tokens: Optional[int] = None,
    prompt_text: Optional[str] = None,
    completion_text: Optional[str] = None,
    total_tokens: Optional[int] = None,
    reasoning_tokens: Optional[int] = None,
    cached_tokens: Optional[int] = None,
    latency_ms: Optional[int] = None,
    provider: Optional[str] = None,
    outcome_reason: Optional[str] = None,
    cost: Optional[float] = None,
    currency: Optional[str] = None,
) -> Dict[str, Any]:
    """Build one normalized usage row without touching the database.

    Missing token counts are estimated from character counts and marked with
    ``tokens_estimated=True``. Explicit ``total_tokens`` wins; otherwise it is
    the sum of prompt and completion tokens. Explicit cost/currency wins over
    the local pricing table.
    """
    estimated = False
    if prompt_tokens is None:
        prompt_tokens = estimate_tokens(prompt_text)
        estimated = True
    if completion_tokens is None:
        completion_tokens = estimate_tokens(completion_text)
        estimated = True
    if total_tokens is None:
        total_tokens = prompt_tokens + completion_tokens
    if cost is None and provider and model:
        computed_cost, computed_currency = estimate_cost(
            provider, model, prompt_tokens, completion_tokens
        )
        cost = computed_cost
        if currency is None:
            currency = computed_currency
    return {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "purpose": purpose,
        "model": model,
        "attempts": attempts,
        "outcome": outcome,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "tokens_estimated": estimated,
        "total_tokens": total_tokens,
        "reasoning_tokens": reasoning_tokens,
        "cached_tokens": cached_tokens,
        "latency_ms": latency_ms,
        "provider": provider,
        "outcome_reason": outcome_reason,
        "cost": cost,
        "currency": currency,
    }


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
    total_tokens: Optional[int] = None,
    reasoning_tokens: Optional[int] = None,
    cached_tokens: Optional[int] = None,
    latency_ms: Optional[int] = None,
    provider: Optional[str] = None,
    outcome_reason: Optional[str] = None,
    cost: Optional[float] = None,
    currency: Optional[str] = None,
) -> None:
    """Insert one usage event. Never raises: a failed write is only logged."""
    row = build_row(
        purpose=purpose,
        model=model,
        attempts=attempts,
        outcome=outcome,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        prompt_text=prompt_text,
        completion_text=completion_text,
        total_tokens=total_tokens,
        reasoning_tokens=reasoning_tokens,
        cached_tokens=cached_tokens,
        latency_ms=latency_ms,
        provider=provider,
        outcome_reason=outcome_reason,
        cost=cost,
        currency=currency,
    )
    try:
        database.insert_llm_usage(row)
    except Exception as exc:
        logger.warning("LLM usage record not written: %s", type(exc).__name__)


def summarize(purpose: Optional[str] = None) -> dict:
    """Totals across all event rows, optionally for one purpose."""
    return database.summarize_llm_usage(purpose)
