"""
Gap API Routes (Module 2)
模块二：Gap 填补 API
"""

from fastapi import APIRouter, HTTPException

from app.models import GapFillRequest, GapFillResponse
from app.modules.resume_gen import GapFiller
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/identify")
async def identify_gaps(user_id: str, jd_skills: list):
    """识别技能差距"""
    try:
        from app.modules.data_entry import ProfileService
        profile = await ProfileService.get_profile(user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        gaps = GapFiller.identify_gaps(profile, jd_skills)
        return {
            "success": True,
            "gaps": gaps
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Gap identification failed: {e}")
        raise HTTPException(status_code=500, detail="Gap identification failed")


@router.post("/questions")
async def get_heuristic_questions(gap_skill: str):
    """获取启发式问题"""
    try:
        questions = GapFiller.generate_heuristic_questions(gap_skill)
        return {
            "success": True,
            "questions": questions
        }
    except Exception as e:
        logger.error(f"Failed to generate questions: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate questions")


@router.post("/fill", response_model=GapFillResponse)
async def fill_gap(request: GapFillRequest):
    """填补 Gap"""
    try:
        star_exp = await GapFiller.fill_gap(
            request.user_id,
            request.gap_skill,
            request.user_input
        )
        return GapFillResponse(
            success=True,
            message=f"成功补充 {request.gap_skill} 相关经历",
            extracted_experience=star_exp
        )
    except Exception as e:
        logger.error(f"Gap filling failed: {e}")
        raise HTTPException(status_code=500, detail="Gap filling failed")
