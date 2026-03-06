"""
Match API Routes (Module 2)
模块二：匹配 API
"""

from fastapi import APIRouter, HTTPException

from app.models import UserProfile, JDAnalysisResult, JDComparisonResult
from app.modules.data_entry import ProfileService
from app.modules.resume_gen import Matcher
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/experiences")
async def match_experiences(user_id: str, jd_analysis: JDAnalysisResult):
    """匹配经历"""
    try:
        profile = await ProfileService.get_profile(user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        scored_experiences = Matcher.match_experiences(profile, jd_analysis)
        return {
            "success": True,
            "matched_experiences": [
                {"experience": exp.model_dump(), "score": score}
                for exp, score in scored_experiences
            ]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Experience matching failed: {e}")
        raise HTTPException(status_code=500, detail="Experience matching failed")


@router.post("/skills")
async def match_skills(user_id: str, jd_analysis: JDAnalysisResult):
    """匹配技能"""
    try:
        profile = await ProfileService.get_profile(user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        matched, gaps = Matcher.match_skills(profile, jd_analysis)
        return {
            "success": True,
            "matched_skills": matched,
            "gaps": gaps
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Skill matching failed: {e}")
        raise HTTPException(status_code=500, detail="Skill matching failed")


@router.post("/comprehensive", response_model=JDComparisonResult)
async def comprehensive_compare(user_id: str, jd_text: str, jd_analysis: JDAnalysisResult):
    """完整对比"""
    try:
        profile = await ProfileService.get_profile(user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        result = Matcher.comprehensive_compare(profile, jd_text, jd_analysis)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Comprehensive comparison failed: {e}")
        raise HTTPException(status_code=500, detail="Comprehensive comparison failed")
