"""AI availability probe (session face)."""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.config import settings
from app.security import require_current_user
from app.services.llm_gateway import resolve_profile, resolve_requires_api_key

router = APIRouter()


@router.get("/status")
async def ai_status(_identity: Dict[str, Any] = Depends(require_current_user)) -> Dict[str, Any]:
    """会话面 AI 可用性探测：读同一套 provider 配置，不发起真实模型调用。"""
    provider = settings.FLUXCV_PROVIDER or "auto"
    base_url = settings.FLUXCV_BASE_URL
    profile = resolve_profile(provider, base_url)
    requires_key = resolve_requires_api_key(profile, base_url)
    has_api_key = bool(settings.FLUXCV_API_KEY)
    return {"has_api_key": has_api_key, "llm_available": has_api_key or not requires_key}
