"""
Experience Structure API Route
导入抽取：把原始经历描述整理为项目信息与点草稿（不写库）
"""

from fastapi import APIRouter

from app.models import ExperienceStructureRequest, ExperienceStructureResponse
from app.modules.data_entry import ExperienceService

router = APIRouter()


@router.post("/structure", response_model=ExperienceStructureResponse)
async def structure_experience(request: ExperienceStructureRequest):
    """将原始描述整理为项目信息与点草稿"""
    return await ExperienceService.structure_experience(request.raw_input)
