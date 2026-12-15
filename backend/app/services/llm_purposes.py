"""
LLM purpose table.

Every LLM call names a purpose. Each purpose has defaults for timeout,
maximum attempts and temperature. Environment variables
``LLM_PURPOSE_<NAME>_TIMEOUT``, ``LLM_PURPOSE_<NAME>_MAX_ATTEMPTS`` and
``LLM_PURPOSE_<NAME>_TEMPERATURE`` override them. Overrides are read on
each lookup, and invalid values raise ``ValueError``.
"""

from __future__ import annotations

import os
from typing import Dict, Literal, Optional

from pydantic import BaseModel, Field, ValidationError


class UnknownPurposeError(KeyError):
    """Raised when a call names a purpose that is not in the table."""


class Purpose(BaseModel):
    name: str
    # "instructor" -> settings.INSTRUCTOR_MODEL, "default" -> settings.DEFAULT_MODEL
    model: Literal["instructor", "default"]
    timeout: float = Field(gt=0)
    max_attempts: int = Field(ge=1)
    temperature: float = Field(ge=0, le=2)


# name, model source, timeout (s), max attempts, temperature
_DEFAULTS: Dict[str, tuple] = {
    "resume_selection": ("instructor", 45, 2, 0.2),
    "gap_fill": ("instructor", 45, 2, 0.2),
    "point_tagging": ("instructor", 120, 2, 0.2),
    "experience_structuring": ("instructor", 120, 3, 0.2),
    "jd_analysis": ("instructor", 120, 3, 0.2),
    "gap_star": ("instructor", 120, 3, 0.2),
    "semantic_match": ("default", 45, 1, 0.1),
    "resume_tailor": ("default", 120, 1, 0.3),
    "optimization": ("default", 120, 1, 0.3),
    "connection_test": ("default", 30, 1, 0.0),
}

PURPOSES = tuple(_DEFAULTS)


def _env_key(name: str, field: str) -> str:
    return f"LLM_PURPOSE_{name.upper()}_{field}"


def get_purpose(name: str) -> Purpose:
    if name not in _DEFAULTS:
        raise UnknownPurposeError(name)
    model, timeout, attempts, temperature = _DEFAULTS[name]
    values = {
        "name": name,
        "model": model,
        "timeout": timeout,
        "max_attempts": attempts,
        "temperature": temperature,
    }
    for field, env_field in (("timeout", "TIMEOUT"),
                             ("max_attempts", "MAX_ATTEMPTS"),
                             ("temperature", "TEMPERATURE")):
        raw = os.environ.get(_env_key(name, env_field))
        if raw is None or raw == "":
            continue
        try:
            values[field] = float(raw) if field != "max_attempts" else int(raw)
        except ValueError as exc:
            raise ValueError(f"{_env_key(name, env_field)} must be a number") from exc
    try:
        return Purpose(**values)
    except Exception as exc:  # pydantic ValidationError -> plain ValueError
        raise ValueError(f"invalid LLM purpose config for {name}: {exc}") from exc


def with_overrides(purpose: Purpose, *, max_attempts: Optional[int] = None,
                   timeout: Optional[float] = None) -> Purpose:
    """A per-call copy with validated overrides. Invalid values raise ValueError."""
    data = purpose.model_dump()
    if max_attempts is not None:
        data["max_attempts"] = max_attempts
    if timeout is not None:
        data["timeout"] = timeout
    try:
        return Purpose(**data)
    except ValidationError as exc:
        raise ValueError(f"invalid override for {purpose.name}: {exc}") from exc


def validate_all() -> None:
    """Check every purpose with the current environment. Call at startup."""
    for name in _DEFAULTS:
        get_purpose(name)
