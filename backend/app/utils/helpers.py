"""
Helper utilities for fluxCV
"""

import uuid
import json
from datetime import datetime
from typing import Any, Optional


def generate_uuid() -> str:
    """Generate a unique identifier"""
    return str(uuid.uuid4())


def get_timestamp() -> str:
    """Get current timestamp in ISO format"""
    return datetime.now().isoformat()


def sanitize_input(text: str, max_length: int = 10000) -> str:
    """Sanitize user input"""
    if not text:
        return ""
    # Basic sanitization
    text = text.strip()
    if len(text) > max_length:
        text = text[:max_length]
    return text


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text to max length"""
    if not text or len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def safe_json_loads(data: str, default: Any = None) -> Any:
    """Safely load JSON string"""
    try:
        return json.loads(data)
    except (json.JSONDecodeError, TypeError):
        return default
