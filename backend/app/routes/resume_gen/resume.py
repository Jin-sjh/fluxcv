"""
Resume API Routes (Module 2)
模块二：简历生成 API
"""

from fastapi import APIRouter, HTTPException

from app.models import ResumeGenerateRequest, ResumeGenerateResponse
from app.modules.data_entry import ProfileService
from app.modules.resume_gen import ResumeGenerator, JDParser
from app.services.llm_gateway import failure_text
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/generate", response_model=ResumeGenerateResponse)
async def generate_resume(request: ResumeGenerateRequest):
    """生成简历

    支持两种方式：
    1. 前端直接传递 profile 对象（优先使用）
    2. 只传递 user_id，后端从数据库获取 profile
    """
    try:
        # 优先使用前端传递的 profile，否则从数据库获取
        if request.profile:
            profile = request.profile
            logger.info(f"Using profile from request for user {request.user_id}")
        else:
            profile = await ProfileService.get_profile(request.user_id)
            if not profile:
                raise HTTPException(status_code=404, detail="User profile not found")
            logger.info(f"Loaded profile from database for user {request.user_id}")

        # 确保 profile 有 user_id
        if not hasattr(profile, 'user_id') or not profile.user_id:
            profile.user_id = request.user_id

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
        raise HTTPException(status_code=500, detail=f"Resume generation failed: {failure_text(e)}")
