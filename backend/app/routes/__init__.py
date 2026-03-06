"""
API Routes Package
"""

from fastapi import APIRouter

from app.routes.profile import router as profile_router
from app.routes.chat import router as chat_router
from app.routes.config import router as config_router
from app.routes.optimization import router as optimization_router
from app.routes.jd import router as jd_router
from app.routes.resume import router as resume_router

# Main API router
api_router = APIRouter()

# Include all route modules
api_router.include_router(profile_router, prefix="/api", tags=["profile"])
api_router.include_router(chat_router, prefix="/api", tags=["chat"])
api_router.include_router(config_router, prefix="/api", tags=["config"])
api_router.include_router(optimization_router, prefix="/api", tags=["optimization"])
api_router.include_router(jd_router, prefix="/api", tags=["jd"])
api_router.include_router(resume_router, prefix="/api", tags=["resume"])

__all__ = ["api_router"]
