"""
Configuration API Routes
Handles model configuration management
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import os

from app.config import settings
from app.utils import get_logger, get_timestamp

logger = get_logger(__name__)
router = APIRouter()


class TestConnectionRequest(BaseModel):
    api_key: Optional[str] = None
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"


class ModelConfigRequest(BaseModel):
    api_key: Optional[str] = None
    base_url: str
    default_model: str
    instructor_model: Optional[str] = None


@router.get("/health")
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
async def test_api_connection(request: TestConnectionRequest = None):
    """Test API connection to AI service"""
    from openai import AsyncOpenAI
    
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
    
    if request and request.api_key:
        test_api_key = request.api_key
        test_base_url = request.base_url
        test_model = request.model
    else:
        test_api_key = settings.FLUXCV_API_KEY
        test_base_url = settings.FLUXCV_BASE_URL
        test_model = request.model if request else settings.DEFAULT_MODEL
    
    result["config"] = {
        "base_url": test_base_url,
        "model": test_model,
    }
    
    if not test_api_key:
        result["error"] = "未提供 API 密钥"
        return result
    
    try:
        # 真正测试API连接
        client = AsyncOpenAI(
            api_key=test_api_key,
            base_url=test_base_url,
            timeout=30.0  # 30秒超时
        )
        
        # 发送一个简单的测试请求
        response = await client.chat.completions.create(
            model=test_model,
            messages=[
                {"role": "user", "content": "Hello, this is a connection test. Please respond with 'OK'."}
            ],
            max_tokens=10,
            temperature=0
        )
        
        if response.choices and response.choices[0].message.content:
            result["success"] = True
            result["response"] = "连接成功"
            result["model_used"] = test_model
        else:
            result["error"] = "API 返回空响应"
            
    except Exception as e:
        error_msg = str(e)
        logger.error(f"API connection test failed: {error_msg}")
        
        # 友好的错误提示
        if "401" in error_msg or "Unauthorized" in error_msg:
            result["error"] = "API 密钥无效或已过期"
        elif "404" in error_msg or "model" in error_msg.lower():
            result["error"] = f"模型 '{test_model}' 不存在或不可用"
        elif "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
            result["error"] = "连接超时，请检查 API 端点是否正确"
        elif "connect" in error_msg.lower():
            result["error"] = "无法连接到 API 端点，请检查网络或 URL 是否正确"
        else:
            result["error"] = f"连接失败: {error_msg}"
        result["error_type"] = type(e).__name__
    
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
    """Update model configuration"""
    try:
        env_path = settings.DATA_DIR.parent / ".env"
        
        env_content = ""
        if env_path.exists():
            with open(env_path, "r", encoding="utf-8") as f:
                env_content = f.read()
        
        lines = env_content.split("\n")
        updated_lines = []
        updated_keys = set()
        
        existing_api_key = settings.FLUXCV_API_KEY or ""
        
        for line in lines:
            if line.startswith("FLUXCV_API_KEY="):
                if request.api_key:
                    updated_lines.append(f"FLUXCV_API_KEY={request.api_key}")
                else:
                    updated_lines.append(line)
                updated_keys.add("FLUXCV_API_KEY")
            elif line.startswith("FLUXCV_BASE_URL="):
                updated_lines.append(f"FLUXCV_BASE_URL={request.base_url}")
                updated_keys.add("FLUXCV_BASE_URL")
            elif line.startswith("DEFAULT_MODEL="):
                updated_lines.append(f"DEFAULT_MODEL={request.default_model}")
                updated_keys.add("DEFAULT_MODEL")
            elif line.startswith("INSTRUCTOR_MODEL="):
                if request.instructor_model:
                    updated_lines.append(f"INSTRUCTOR_MODEL={request.instructor_model}")
                else:
                    updated_lines.append(line)
                updated_keys.add("INSTRUCTOR_MODEL")
            else:
                updated_lines.append(line)
        
        if "FLUXCV_API_KEY" not in updated_keys:
            if request.api_key:
                updated_lines.append(f"FLUXCV_API_KEY={request.api_key}")
            elif existing_api_key:
                updated_lines.append(f"FLUXCV_API_KEY={existing_api_key}")
        if "FLUXCV_BASE_URL" not in updated_keys:
            updated_lines.append(f"FLUXCV_BASE_URL={request.base_url}")
        if "DEFAULT_MODEL" not in updated_keys:
            updated_lines.append(f"DEFAULT_MODEL={request.default_model}")
        if "INSTRUCTOR_MODEL" not in updated_keys and request.instructor_model:
            updated_lines.append(f"INSTRUCTOR_MODEL={request.instructor_model}")
        
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(updated_lines))
        
        os.environ["FLUXCV_BASE_URL"] = request.base_url
        os.environ["DEFAULT_MODEL"] = request.default_model
        if request.instructor_model:
            os.environ["INSTRUCTOR_MODEL"] = request.instructor_model
        if request.api_key:
            os.environ["FLUXCV_API_KEY"] = request.api_key
        
        settings.FLUXCV_BASE_URL = request.base_url
        settings.DEFAULT_MODEL = request.default_model
        settings.INSTRUCTOR_MODEL = request.instructor_model or request.default_model
        
        return {
            "success": True,
            "message": "配置已保存，立即生效",
            "config": {
                "base_url": request.base_url,
                "default_model": request.default_model,
                "instructor_model": request.instructor_model or request.default_model,
            }
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"保存配置失败: {str(e)}"
        }
