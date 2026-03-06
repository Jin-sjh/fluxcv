"""
Data Entry API Routes
模块一：数据录入系统 API
"""

from fastapi import APIRouter
from .profile import router as profile_router
from .experience import router as experience_router

data_entry_router = APIRouter()

data_entry_router.include_router(profile_router, prefix="/profile", tags=["data-entry-profile"])
data_entry_router.include_router(experience_router, prefix="/experience", tags=["data-entry-experience"])
