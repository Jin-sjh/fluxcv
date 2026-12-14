"""
Profile API Routes (Module 1)
模块一：用户档案管理 API
"""

from fastapi import APIRouter, HTTPException
from typing import List

from app.models import UserProfile
from app.modules.data_entry import ProfileService
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get("/{user_id}", response_model=UserProfile)
async def get_user_profile(user_id: str):
    """获取用户档案"""
    profile = await ProfileService.get_profile(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")
    return profile


@router.post("/{user_id}")
async def update_profile(user_id: str, profile: UserProfile):
    """更新用户档案：只更新请求体里出现的字段"""
    fields_sent = set(profile.model_fields_set) - {"user_id"}
    profile.user_id = user_id
    success = await ProfileService.update_profile(user_id, profile, fields_sent)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update profile")
    return {"success": True, "user_id": user_id}


@router.delete("/{user_id}")
async def delete_user(user_id: str):
    """删除用户档案及所有关联数据"""
    from app.database import Database
    success = await Database.delete_user(user_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete user")
    return {"success": True, "user_id": user_id}
