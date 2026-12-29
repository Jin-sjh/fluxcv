"""
Experience Structure API Route
导入抽取：把原始经历描述整理为项目信息与点草稿（不写库）
"""

from fastapi import APIRouter, Depends

from app.models import ExperienceStructureRequest, ExperienceStructureResponse
from app.modules.data_entry import ExperienceService
from app.security import require_current_user

router = APIRouter()


@router.post("/structure", response_model=ExperienceStructureResponse)
async def structure_experience(
    request: ExperienceStructureRequest,
    identity: dict = Depends(require_current_user),
):
    """将原始描述整理为项目信息与点草稿"""
    return await ExperienceService.structure_experience(
        request.raw_input, user_id=identity["user_id"]
    )
