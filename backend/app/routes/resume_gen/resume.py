"""
Resume API Routes (Module 2)
模块二：简历生成 API
"""

from fastapi import APIRouter, HTTPException

from app.models import ResumeGenerateRequest, ResumeGenerateResponse
from app.modules.data_entry import ProfileService
from app.modules.resume_gen import ResumeGenerator, JDParser
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/generate", response_model=ResumeGenerateResponse)
async def generate_resume(request: ResumeGenerateRequest):
    """生成简历"""
    try:
        profile = await ProfileService.get_profile(request.user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        jd_analysis = await JDParser.parse_async(request.jd_text)
        resume_content = await ResumeGenerator.generate(profile, request.jd_text, jd_analysis)
        
        return ResumeGenerateResponse(
            resume=resume_content,
            suggestions=["简历生成成功"]
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Resume generation failed: {e}")
        raise HTTPException(status_code=500, detail="Resume generation failed")
