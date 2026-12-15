"""
Configuration API Routes
Handles model configuration management
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
import os

from app.config import settings
from app.services import llm_gateway
from app.services.llm_gateway import GatewayError
from app.utils import get_logger, get_timestamp

logger = get_logger(__name__)
router = APIRouter()
# Open routes (no admin token): see app/routes/__init__.py.
public_router = APIRouter()


# A model name is letters, digits and . _ : / - only. This also rejects newlines,
# so a value can never add a line to .env (for example a FLUXCV_BASE_URL line).
MODEL_NAME_PATTERN = r"^[A-Za-z0-9._:/\-]{1,100}$"


class ModelConfigRequest(BaseModel):
    """Model names only. The key and the base URL are never accepted here."""
    default_model: str = Field(pattern=MODEL_NAME_PATTERN)
    instructor_model: Optional[str] = Field(default=None, pattern=MODEL_NAME_PATTERN)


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
async def test_api_connection():
    """Test the server's LLM configuration. The request body is ignored."""
    logger.debug("test_api_connection called")

    result = {
        "success": False,
        "timestamp": get_timestamp(),
        "config": {
            "base_url": settings.FLUXCV_BASE_URL,
            "model": settings.DEFAULT_MODEL,
        },
        "error": None
    }

    if not settings.FLUXCV_API_KEY:
        result["error"] = "未提供 API 密钥"
        return result

    try:
        reply = await llm_gateway.check_connection(
            [{"role": "user", "content": "Hello, this is a connection test. Please respond with 'OK'."}]
        )
        if reply:
            result["success"] = True
            result["response"] = "连接成功"
            result["model_used"] = settings.DEFAULT_MODEL
        else:
            result["error"] = "API 返回空响应"

    except GatewayError as e:
        if e.kind == "not_configured":
            result["error"] = "未提供 API 密钥"
            return result
        error_msg = e.detail or e.kind  # already redacted; never returned to the client
        logger.error(f"API connection test failed: {error_msg}")

        # 友好的错误提示（error_msg 已脱敏）
        if e.kind == "timeout":
            result["error"] = "连接超时，请检查 API 端点是否正确"
        elif "401" in error_msg or "Unauthorized" in error_msg:
            result["error"] = "API 密钥无效或已过期"
        elif "404" in error_msg or "model" in error_msg.lower():
            result["error"] = f"模型 '{settings.DEFAULT_MODEL}' 不存在或不可用"
        elif "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
            result["error"] = "连接超时，请检查 API 端点是否正确"
        elif "connect" in error_msg.lower():
            result["error"] = "无法连接到 API 端点，请检查网络或 URL 是否正确"
        else:
            result["error"] = "连接失败，请检查服务端配置或稍后重试"
        result["error_type"] = e.kind

    return result


@router.get("/config")
async def get_model_config():
    """Get current model configuration"""
    return {
        "success": True,
        "config": {
            "base_url": settings.FLUXCV_BASE_URL,
            "default_model": settings.DEFAULT_MODEL,
            "instructor_model": settings.INSTRUCTOR_MODEL,
            "has_api_key": bool(settings.FLUXCV_API_KEY),
        }
    }


@router.post("/config")
async def update_model_config(request: ModelConfigRequest):
    """Update model names. The key and the base URL are read-only here."""
    try:
        env_path = settings.DATA_DIR.parent / ".env"

        env_content = ""
        if env_path.exists():
            with open(env_path, "r", encoding="utf-8") as f:
                env_content = f.read()

        instructor = request.instructor_model or request.default_model
        wanted = {"DEFAULT_MODEL": request.default_model}
        if request.instructor_model:
            wanted["INSTRUCTOR_MODEL"] = request.instructor_model

        lines = env_content.split("\n")
        updated_lines = []
        seen = set()
        for line in lines:
            key = line.split("=", 1)[0] if "=" in line else None
            if key in wanted:
                updated_lines.append(f"{key}={wanted[key]}")
                seen.add(key)
            else:
                updated_lines.append(line)  # includes FLUXCV_API_KEY and FLUXCV_BASE_URL, untouched
        for key, value in wanted.items():
            if key not in seen:
                updated_lines.append(f"{key}={value}")

        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(updated_lines))

        os.environ["DEFAULT_MODEL"] = request.default_model
        if request.instructor_model:
            os.environ["INSTRUCTOR_MODEL"] = request.instructor_model

        settings.DEFAULT_MODEL = request.default_model
        settings.INSTRUCTOR_MODEL = instructor

        return {
            "success": True,
            "message": "配置已保存，立即生效",
            "config": {
                "base_url": settings.FLUXCV_BASE_URL,
                "default_model": request.default_model,
                "instructor_model": instructor,
            }
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"保存配置失败: {str(e)}"
        }
