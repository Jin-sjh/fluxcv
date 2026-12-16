"""Remove secrets from text before it reaches logs."""

import re
from typing import Iterable

from app.config import settings

_TOKEN_PATTERNS = [
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9_\-]{6,}"),
]


def redact(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Replace the configured API key, extra secrets and common token shapes.

    The configured key is read at call time, so changes to settings take
    effect at once.
    """
    out = str(text)
    secrets = [settings.FLUXCV_API_KEY, *extra_secrets]
    for secret in secrets:
        if secret:
            out = out.replace(secret, "***")
    for pattern in _TOKEN_PATTERNS:
        out = pattern.sub("***", out)
    return out
