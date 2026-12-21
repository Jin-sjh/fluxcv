"""
Data Entry API Routes
模块一：数据录入系统 API
"""

from fastapi import APIRouter
from .profile import router as profile_router
from .experience import router as experience_router
from app.database import Database

data_entry_router = APIRouter()

data_entry_router.include_router(profile_router, prefix="/profile", tags=["data-entry-profile"])
data_entry_router.include_router(experience_router, prefix="/experience", tags=["data-entry-experience"])

# 获取所有用户列表：管理诊断端点，运维面（管理令牌），不放业务会话面
data_entry_ops_router = APIRouter()


@data_entry_ops_router.get("/profiles")
async def get_all_profiles():
    """获取所有用户列表"""
    users = await Database.get_all_profiles()
    return {"users": users}
