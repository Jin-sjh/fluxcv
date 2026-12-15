"""
Services Package

The gateway is the public entry point for LLM calls. ``reset_clients`` is
kept for the test setup and for configuration changes.
"""

from .llm_gateway import (
    GatewayError,
    structured,
    text,
    text_sync,
    check_connection,
)
from .llm_service import reset_clients

__all__ = [
    "GatewayError",
    "structured",
    "text",
    "text_sync",
    "check_connection",
    "reset_clients",
]
