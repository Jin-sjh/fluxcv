"""
LLM client factory and JSON helpers.

Business code does not use this module directly: it calls the gateway
(``app.services.llm_gateway``), which owns timeouts, retries, failure
classes, usage logging and redaction. The clients here are created lazily
from server settings, with the SDK's own retries disabled.
"""

import re
from typing import Optional

from openai import OpenAI, AsyncOpenAI

from app.config import settings
from app.exceptions import LLMException


def extract_json_from_content(content: str) -> str:
    """
    Extract JSON from content that may be wrapped in markdown code blocks.
    
    Handles formats like:
    - ```json\n{...}\n```
    - ```\n{...}\n```
    - {...}
    """
    if not content:
        return content
    
    content = content.strip()
    
    json_block_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
    match = re.search(json_block_pattern, content, re.DOTALL)
    if match:
        return match.group(1).strip()
    
    json_start = content.find('{')
    json_end = content.rfind('}')
    if json_start != -1 and json_end != -1 and json_end > json_start:
        return content[json_start:json_end + 1]
    
    return content


_async_client: Optional[AsyncOpenAI] = None
_sync_client: Optional[OpenAI] = None


def get_async_openai_client() -> AsyncOpenAI:
    """Get or create async OpenAI client"""
    global _async_client
    
    if _async_client is None:
        if not settings.FLUXCV_API_KEY:
            raise LLMException("FLUXCV_API_KEY is not configured")
        
        _async_client = AsyncOpenAI(
            api_key=settings.FLUXCV_API_KEY,
            base_url=settings.FLUXCV_BASE_URL,
            max_retries=0,  # retries are owned by the gateway
        )
    
    return _async_client


def get_sync_openai_client() -> OpenAI:
    """Get or create sync OpenAI client"""
    global _sync_client
    
    if _sync_client is None:
        if not settings.FLUXCV_API_KEY:
            raise LLMException("FLUXCV_API_KEY is not configured")
        
        _sync_client = OpenAI(
            api_key=settings.FLUXCV_API_KEY,
            base_url=settings.FLUXCV_BASE_URL,
            max_retries=0,  # retries are owned by the gateway
        )
    
    return _sync_client


def reset_clients():
    """Reset all client instances (used when config changes)"""
    global _async_client, _sync_client
    _async_client = None
    _sync_client = None


def create_async_client(api_key: str, base_url: Optional[str] = None) -> AsyncOpenAI:
    """Build a one-off async client for a transient connection test."""
    return AsyncOpenAI(
        api_key=api_key,
        base_url=base_url or settings.FLUXCV_BASE_URL,
        max_retries=0,
    )
