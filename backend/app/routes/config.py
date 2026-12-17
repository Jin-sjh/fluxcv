"""
Configuration API Routes
Handles model configuration management
"""

import asyncio
import time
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
from app.services.llm_errors import KIND_UPSTREAM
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


_ROLE_LABELS = {
    "default": "默认模型",
    "instructor": "结构化输出模型",
}

_CONNECTION_ERROR_TEXT = {
    "not_configured": "未提供 API 密钥",
    "timeout": "连接超时，请检查 API 端点是否正确",
    "auth_failed": "API 密钥无效或已过期",
    "temperature_rejected": "模型不支持当前 temperature 参数",
    "rate_limited": "请求过于频繁或额度不足，请稍后重试",
    "bad_request": "请求参数被服务拒绝，请检查模型名称与配置",
    "context_length": "输入内容超出模型上下文长度限制",
    "content_filter": "模型返回内容被安全策略拦截",
    "connection_error": "无法连接到 API 端点，请检查网络或 URL 是否正确",
    "upstream_error": "连接失败，请检查服务端配置或稍后重试",
}


def _connection_error_text(exc: GatewayError, model: str) -> str:
    if exc.cause == "model_not_found":
        return f"模型 '{model}' 不存在或不可用"
    return _CONNECTION_ERROR_TEXT.get(
        exc.cause, _CONNECTION_ERROR_TEXT["upstream_error"]
    )


def _connection_targets(model: Optional[str],
                        instructor_model: Optional[str]) -> list:
    """Determine which models the connection test should cover and in what order."""
    if model is None:
        default_model = settings.DEFAULT_MODEL
        saved_instructor = (settings.INSTRUCTOR_MODEL or "").strip()
        targets = [{"role": "default", "model": default_model}]
        if saved_instructor and saved_instructor != default_model:
            targets.append({"role": "instructor", "model": saved_instructor})
        return targets
    targets = [{"role": "default", "model": model}]
    if instructor_model and instructor_model != model:
        targets.append({"role": "instructor", "model": instructor_model})
    return targets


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
    """Test LLM configuration, optionally with unsaved temporary values.

    Without ``model`` the saved default and instructor models are tested when
    they differ; with ``model`` and a differing ``instructor_model`` the draft
    pair is tested. Only an explicit ``api_key``/``base_url``/``provider``
    uses a one-off client. Errors map failure causes to fixed Chinese text.
    """
    logger.debug("test_api_connection called")
    _sync_config()

    temp_key = request.api_key if request else None
    temp_base_url = request.base_url if request else None
    temp_provider = request.provider if request else None
    temp_model = request.model if request else None
    temp_instructor = request.instructor_model if request else None

    effective_base_url = temp_base_url or settings.FLUXCV_BASE_URL
    primary_model = temp_model or settings.DEFAULT_MODEL
    targets = _connection_targets(temp_model, temp_instructor)
    messages = [{
        "role": "user",
        "content": "Hello, this is a connection test. Please respond with 'OK'.",
    }]

    async def run_target(target: dict) -> dict:
        started = time.perf_counter()
        item = {
            "role": target["role"],
            "model": target["model"],
            "success": False,
            "response": None,
            "error": None,
            "error_type": None,
            "latency_ms": 0,
        }
        try:
            # A completed chat call proves key, endpoint and model work; content
            # may be empty for reasoning models whose visible answer exceeds
            # max_tokens, so empty replies still count as success.
            await llm_gateway.check_connection(
                messages,
                api_key=temp_key,
                base_url=temp_base_url,
                provider=temp_provider,
                model=target["model"],
            )
        except GatewayError as exc:
            logger.warning("API connection test failed: %s", exc.kind)
            item["error"] = _connection_error_text(exc, target["model"])
            item["error_type"] = exc.kind
        except Exception:
            logger.error("API connection test failed unexpectedly")
            item["error"] = _CONNECTION_ERROR_TEXT[KIND_UPSTREAM]
            item["error_type"] = KIND_UPSTREAM
        else:
            item["success"] = True
            item["response"] = "连接成功"
        item["latency_ms"] = int(round((time.perf_counter() - started) * 1000))
        return item

    results = list(await asyncio.gather(*(run_target(target) for target in targets)))

    result = {
        "success": all(item["success"] for item in results),
        "timestamp": get_timestamp(),
        "config": {
            "base_url": effective_base_url,
            "model": primary_model,
        },
        "error": None,
        "results": results,
    }
    failures = [item for item in results if not item["success"]]
    if not failures:
        result["response"] = "连接成功"
        result["model_used"] = primary_model
        return result

    first = failures[0]
    result["error_type"] = first["error_type"]
    if len(results) == 1:
        result["error"] = first["error"]
    else:
        label = _ROLE_LABELS.get(first["role"], first["role"])
        result["error"] = f"{label}（{first['model']}）：{first['error']}"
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
