"""
Configuration API Routes
Handles model configuration management
"""

from typing import Optional

from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

import app.config as app_config
from app.config import settings
from app.models.model_config import (
    API_KEY_ERROR,
    BASE_URL_ERROR,
    MODEL_NAME_ERROR,
    ModelConfigRequest,
    TestConnectionRequest,
)
from app.services import llm_gateway, llm_service
from app.services.llm_gateway import GatewayError
from app.services.llm_profiles import (
    PROVIDER_ERROR,
    resolve_profile,
    resolve_requires_api_key,
)
from app.services.model_config import clear_api_key, save_config
from app.utils import get_logger, get_timestamp

logger = get_logger(__name__)

_GENERIC_VALIDATION_ERROR = "请求参数无效"
_FIXED_MESSAGES = {API_KEY_ERROR, BASE_URL_ERROR, MODEL_NAME_ERROR, PROVIDER_ERROR}
_FIELD_MESSAGES = {
    "api_key": API_KEY_ERROR,
    "base_url": BASE_URL_ERROR,
    "default_model": MODEL_NAME_ERROR,
    "instructor_model": MODEL_NAME_ERROR,
    "model": MODEL_NAME_ERROR,
    "provider": PROVIDER_ERROR,
}


def _validation_message(exc: RequestValidationError) -> str:
    for error in exc.errors():
        for part in error.get("loc", ()):
            if part in _FIELD_MESSAGES:
                return _FIELD_MESSAGES[part]
        msg = error.get("msg")
        if msg in _FIXED_MESSAGES:
            return msg
    return _GENERIC_VALIDATION_ERROR


class _ConfigRoute(APIRoute):
    """Map config request validation errors to fixed text without echoing input."""

    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            try:
                return await original(request)
            except RequestValidationError as exc:
                return JSONResponse(
                    status_code=422,
                    content={
                        "status": "error",
                        "code": "HTTP_ERROR",
                        "message": _validation_message(exc),
                    },
                )

        return handler


router = APIRouter(route_class=_ConfigRoute)
# Open routes (no admin token): see app/routes/__init__.py.
public_router = APIRouter()


def _sync_config() -> None:
    """Pick up .env changes made by other processes before handling a request."""
    if app_config.refresh_settings_from_env_file():
        llm_service.reset_clients()


def _config_payload() -> dict:
    provider = settings.FLUXCV_PROVIDER or "auto"
    base_url = settings.FLUXCV_BASE_URL
    profile = resolve_profile(provider, base_url)
    requires_key = resolve_requires_api_key(profile, base_url)
    has_api_key = bool(settings.FLUXCV_API_KEY)
    return {
        "base_url": base_url,
        "default_model": settings.DEFAULT_MODEL,
        "instructor_model": settings.INSTRUCTOR_MODEL,
        "has_api_key": has_api_key,
        "provider": provider,
        "requires_api_key": requires_key,
        "llm_available": has_api_key or not requires_key,
    }


@public_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": get_timestamp(),
        "services": {
            "api": "ok"
        }
    }


@router.post("/test-connection")
async def test_api_connection(request: Optional[TestConnectionRequest] = None):
    """Test LLM configuration, optionally with unsaved temporary values."""
    logger.debug("test_api_connection called")
    _sync_config()

    temp_key = request.api_key if request else None
    temp_base_url = request.base_url if request else None
    temp_model = request.model if request else None
    transient = any(v is not None for v in (temp_key, temp_base_url, temp_model))
    effective_key = temp_key or settings.FLUXCV_API_KEY
    effective_base_url = temp_base_url or settings.FLUXCV_BASE_URL
    effective_model = temp_model or settings.DEFAULT_MODEL

    result = {
        "success": False,
        "timestamp": get_timestamp(),
        "config": {
            "base_url": effective_base_url,
            "model": effective_model,
        },
        "error": None
    }

    if not effective_key:
        result["error"] = "未提供 API 密钥"
        return result

    try:
        messages = [{"role": "user", "content": "Hello, this is a connection test. Please respond with 'OK'."}]
        if transient:
            await llm_gateway.check_connection(
                messages,
                api_key=effective_key,
                base_url=effective_base_url,
                model=effective_model,
            )
        else:
            await llm_gateway.check_connection(messages)
        # A completed chat call proves key, endpoint and model work; content may
        # be empty for reasoning models whose visible answer exceeds max_tokens.
        result["success"] = True
        result["response"] = "连接成功"
        result["model_used"] = effective_model

    except GatewayError as e:
        if e.kind == "not_configured":
            result["error"] = "未提供 API 密钥"
            return result
        error_msg = e.detail or e.kind
        lowered_error = error_msg.lower()
        logger.error("API connection test failed: %s", e.kind)

        # 友好的错误提示（error_msg 已脱敏）
        if e.kind == "timeout":
            result["error"] = "连接超时，请检查 API 端点是否正确"
        elif "401" in error_msg or "Unauthorized" in error_msg:
            result["error"] = "API 密钥无效或已过期"
        elif "temperature" in lowered_error:
            result["error"] = "模型不支持当前 temperature 参数"
        elif ("404" in error_msg or "model_not_found" in lowered_error
              or "does not exist" in lowered_error or "unknown model" in lowered_error
              or "invalid model" in lowered_error or "model not found" in lowered_error):
            result["error"] = f"模型 '{effective_model}' 不存在或不可用"
        elif "timeout" in lowered_error or "timed out" in lowered_error:
            result["error"] = "连接超时，请检查 API 端点是否正确"
        elif "connect" in lowered_error:
            result["error"] = "无法连接到 API 端点，请检查网络或 URL 是否正确"
        else:
            result["error"] = "连接失败，请检查服务端配置或稍后重试"
        result["error_type"] = e.kind

    return result


@router.get("/config")
async def get_model_config():
    """Get current model configuration"""
    _sync_config()
    return {
        "success": True,
        "config": _config_payload(),
    }


@router.post("/config")
async def update_model_config(request: ModelConfigRequest):
    """Update model configuration, optionally saving a new key and base URL."""
    _sync_config()
    try:
        save_config(
            default_model=request.default_model,
            instructor_model=request.instructor_model,
            api_key=request.api_key,
            base_url=request.base_url,
            provider=request.provider,
        )
    except Exception:
        logger.error("保存模型配置失败")
        return {
            "success": False,
            "message": "保存配置失败",
        }
    return {
        "success": True,
        "message": "配置已保存，立即生效",
        "config": _config_payload(),
    }


@router.delete("/config/api-key")
async def clear_model_api_key():
    """Clear the saved API key. Other configuration stays unchanged."""
    _sync_config()
    try:
        clear_api_key()
    except Exception:
        logger.error("清除 API 密钥失败")
        return {
            "success": False,
            "message": "清除 API 密钥失败",
        }
    return {
        "success": True,
        "message": "API 密钥已清除",
        "config": _config_payload(),
    }
