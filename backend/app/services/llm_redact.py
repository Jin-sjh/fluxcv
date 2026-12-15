"""Remove secrets from text before it reaches logs."""

import re

from app.config import settings

_TOKEN_PATTERNS = [
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9_\-]{6,}"),
]


def redact(text: str) -> str:
    """Replace the configured API key and common token shapes with ``***``.

    The key is read at call time, so changes to settings take effect at once.
    """
    out = str(text)
    key = settings.FLUXCV_API_KEY
    if key:
        out = out.replace(key, "***")
    for pattern in _TOKEN_PATTERNS:
        out = pattern.sub("***", out)
    return out
