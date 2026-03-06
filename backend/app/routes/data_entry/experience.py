"""
Experience API Routes (Module 1)
模块一：经历管理 API
"""

from fastapi import APIRouter, HTTPException
from typing import List

from app.models import Experience
from app.modules.data_entry import ExperienceService
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get("/{user_id}", response_model=List[Experience])
async def get_experiences(user_id: str):
    """获取用户所有经历"""
    return await ExperienceService.get_experiences(user_id)


@router.post("/{user_id}")
async def add_experience(user_id: str, experience: Experience):
    """添加新经历"""
    exp_id = await ExperienceService.add_experience(user_id, experience)
    return {"success": True, "experience_id": exp_id}


@router.delete("/{user_id}/{experience_id}")
async def delete_experience(user_id: str, experience_id: str):
    """删除经历"""
    success = await ExperienceService.delete_experience(user_id, experience_id)
    if not success:
        raise HTTPException(status_code=404, detail="Experience not found")
    return {"success": True}


@router.post("/structure")
async def structure_experience(raw_input: str):
    """将原始描述结构化"""
    try:
        star_exp = await ExperienceService.structure_experience(raw_input)
        return {"success": True, "structured": star_exp}
    except Exception as e:
        logger.error(f"Failed to structure experience: {e}")
        raise HTTPException(status_code=500, detail="Failed to structure experience")
