"""
LLM Service Module
Encapsulates all LLM API interactions
"""

import json
import re
import time
import asyncio
from typing import List, Optional, Dict, Any, AsyncGenerator
from openai import OpenAI, AsyncOpenAI

from app.config import settings
from app.utils import get_logger
from app.exceptions import LLMException

logger = get_logger(__name__)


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


class OpenAICompatibleClient:
    """
    Client wrapper for any OpenAI-compatible LLM service
    Supports sync, async, and streaming calls
    """
    
    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str
    ):
        self.model = model
        self._api_key = api_key
        self._base_url = base_url
        
        logger.info(f"Initializing OpenAICompatibleClient")
        logger.debug(f"Model: {model}, Base URL: {base_url}")
        
        self._sync_client = OpenAI(api_key=api_key, base_url=base_url)
        self._async_client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    
    def generate(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.7
    ) -> str:
        """Synchronous LLM call"""
        logger.info("Calling LLM (sync)...")
        
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            response = self._sync_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
            )
            
            answer = response.choices[0].message.content
            logger.info("LLM response received successfully")
            return answer
            
        except Exception as e:
            logger.error(f"LLM API error: {e}")
            raise LLMException(
                message="Failed to call LLM API",
                original_error=str(e)
            )
    
    async def generate_async(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.7
    ) -> str:
        """Asynchronous LLM call"""
        logger.info("Calling LLM (async)...")
        
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            response = await self._async_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
            )
            
            answer = response.choices[0].message.content
            logger.info("LLM response received successfully")
            return answer
            
        except Exception as e:
            logger.error(f"LLM API error: {e}")
            raise LLMException(
                message="Failed to call LLM API",
                original_error=str(e)
            )
    
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.7
    ) -> AsyncGenerator[str, None]:
        """Streaming LLM call"""
        logger.info("Calling LLM (streaming)...")
        
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            response = await self._async_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                stream=True,
            )
            
            async for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"Streaming LLM API error: {e}")
            yield f"Error: {str(e)}"
    
    def generate_json(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2
    ) -> dict:
        """Synchronous LLM call with JSON response"""
        logger.info("Calling LLM (JSON mode)...")
        
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            response = self._sync_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            return json.loads(content)
            
        except Exception as e:
            logger.error(f"JSON LLM API error: {e}")
            return {"error": str(e)}
    
    async def generate_json_async(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2
    ) -> dict:
        """Asynchronous LLM call with JSON response"""
        logger.info("Calling LLM (async JSON mode)...")
        
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            response = await self._async_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            return json.loads(content)
            
        except Exception as e:
            logger.error(f"Async JSON LLM API error: {e}")
            return {"error": str(e)}


def create_instructor_response(
    response_model,
    messages: List[dict],
    model: Optional[str] = None,
    temperature: float = 0.2,
    max_retries: int = 3,
    fallback: Optional[dict] = None
):
    """
    Create structured output using OpenAI JSON mode (instructor replacement)
    
    Args:
        response_model: Pydantic model for response validation
        messages: Chat messages
        model: Model to use
        temperature: Temperature setting
        max_retries: Maximum retry attempts
        fallback: Fallback data if all retries fail
        
    Returns:
        Validated response model instance
    """
    from app.services.llm_service import get_llm_client
    
    client = get_llm_client()
    use_model = model or settings.INSTRUCTOR_MODEL
    
    logger.debug(f"instructor_create called with model={use_model}")
    
    for attempt in range(max_retries):
        try:
            response = client._sync_client.chat.completions.create(
                model=use_model,
                messages=messages,
                temperature=temperature,
            )
            
            content = response.choices[0].message.content
            logger.debug(f"Raw response: {content[:500] if content else 'None'}")
            
            if not content:
                raise ValueError("Empty response from LLM")
            
            extracted_content = extract_json_from_content(content)
            logger.debug(f"Extracted JSON: {extracted_content[:500] if extracted_content else 'None'}")
            
            json_data = json.loads(extracted_content)
            return response_model(**json_data)
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error (attempt {attempt + 1}/{max_retries}): {e}")
            logger.error(f"Failed to parse content: {content[:500] if content else 'None'}")
            
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                logger.error("Max retries reached. Using fallback data.")
                
                if fallback is not None:
                    logger.info("Returning fallback data")
                    return response_model(**fallback)
                else:
                    raise LLMException(
                        message="Failed to parse JSON from LLM response",
                        original_error=str(e)
                    )
        except Exception as e:
            logger.error(f"instructor_create failed (attempt {attempt + 1}/{max_retries}): {e}")
            
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                logger.error("Max retries reached. Using fallback data.")
                
                if fallback is not None:
                    logger.info("Returning fallback data")
                    return response_model(**fallback)
                else:
                    raise LLMException(
                        message="Failed to get structured output from LLM",
                        original_error=str(e)
                    )


async def create_instructor_response_async(
    response_model,
    messages: List[dict],
    model: Optional[str] = None,
    temperature: float = 0.2,
    max_retries: int = 3,
    fallback: Optional[dict] = None
):
    """
    Async version of create_instructor_response
    
    Create structured output using OpenAI JSON mode (instructor replacement)
    
    Args:
        response_model: Pydantic model for response validation
        messages: Chat messages
        model: Model to use
        temperature: Temperature setting
        max_retries: Maximum retry attempts
        fallback: Fallback data if all retries fail
        
    Returns:
        Validated response model instance
    """
    client = get_async_openai_client()
    use_model = model or settings.INSTRUCTOR_MODEL
    
    logger.debug(f"create_instructor_response_async called with model={use_model}")
    
    for attempt in range(max_retries):
        try:
            response = await client.chat.completions.create(
                model=use_model,
                messages=messages,
                temperature=temperature,
            )
            
            content = response.choices[0].message.content
            logger.debug(f"Raw response: {content[:500] if content else 'None'}")
            
            if not content:
                raise ValueError("Empty response from LLM")
            
            extracted_content = extract_json_from_content(content)
            logger.debug(f"Extracted JSON: {extracted_content[:500] if extracted_content else 'None'}")
            
            json_data = json.loads(extracted_content)
            return response_model(**json_data)
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error (attempt {attempt + 1}/{max_retries}): {e}")
            logger.error(f"Failed to parse content: {content[:500] if content else 'None'}")
            
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                logger.info(f"Retrying in {wait_time} seconds...")
                await asyncio.sleep(wait_time)
            else:
                logger.error("Max retries reached. Using fallback data.")
                
                if fallback is not None:
                    logger.info("Returning fallback data")
                    return response_model(**fallback)
                else:
                    raise LLMException(
                        message="Failed to parse JSON from LLM response",
                        original_error=str(e)
                    )
        except Exception as e:
            logger.error(f"create_instructor_response_async failed (attempt {attempt + 1}/{max_retries}): {e}")
            
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                logger.info(f"Retrying in {wait_time} seconds...")
                await asyncio.sleep(wait_time)
            else:
                logger.error("Max retries reached. Using fallback data.")
                
                if fallback is not None:
                    logger.info("Returning fallback data")
                    return response_model(**fallback)
                else:
                    raise LLMException(
                        message="Failed to get structured output from LLM",
                        original_error=str(e)
                    )


_llm_client: Optional[OpenAICompatibleClient] = None
_async_client: Optional[AsyncOpenAI] = None
_sync_client: Optional[OpenAI] = None


def get_llm_client() -> OpenAICompatibleClient:
    """Get or create LLM client instance"""
    global _llm_client
    
    if _llm_client is None:
        if not settings.FLUXCV_API_KEY:
            raise LLMException("FLUXCV_API_KEY is not configured")
        
        _llm_client = OpenAICompatibleClient(
            model=settings.DEFAULT_MODEL,
            api_key=settings.FLUXCV_API_KEY,
            base_url=settings.FLUXCV_BASE_URL,
        )
    
    return _llm_client


def get_async_openai_client() -> AsyncOpenAI:
    """Get or create async OpenAI client"""
    global _async_client
    
    if _async_client is None:
        if not settings.FLUXCV_API_KEY:
            raise LLMException("FLUXCV_API_KEY is not configured")
        
        _async_client = AsyncOpenAI(
            api_key=settings.FLUXCV_API_KEY,
            base_url=settings.FLUXCV_BASE_URL,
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
        )
    
    return _sync_client


def reset_clients():
    """Reset all client instances (used when config changes)"""
    global _llm_client, _async_client, _sync_client
    _llm_client = None
    _async_client = None
    _sync_client = None
