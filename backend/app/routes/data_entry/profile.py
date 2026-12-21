"""
Profile API Routes (Module 1)
模块一：用户档案管理 API
"""

from fastapi import APIRouter, Depends, HTTPException
from typing import List

from app.models import UserProfile
from app.modules.data_entry import ProfileService
from app.security import ensure_own_identity, require_current_user
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get("/{user_id}", response_model=UserProfile)
async def get_user_profile(user_id: str, identity: dict = Depends(require_current_user)):
    """获取用户档案"""
    ensure_own_identity(user_id, identity)
    profile = await ProfileService.get_profile(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")
    return profile


@router.post("/{user_id}")
async def update_profile(user_id: str, profile: UserProfile, identity: dict = Depends(require_current_user)):
    """更新用户档案：只更新请求体里出现的字段"""
    ensure_own_identity(user_id, identity)
    fields_sent = set(profile.model_fields_set) - {"user_id"}
    profile.user_id = user_id
    success = await ProfileService.update_profile(user_id, profile, fields_sent)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update profile")
    return {"success": True, "user_id": user_id}


@router.delete("/{user_id}")
async def delete_user(user_id: str, identity: dict = Depends(require_current_user)):
    """删除用户档案及所有关联数据"""
    ensure_own_identity(user_id, identity)
    from app.database import Database
    success = await Database.delete_user(user_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete user")
    return {"success": True, "user_id": user_id}
