"""
JD API Routes (Module 2)
模块二：JD 解析 API
"""

from fastapi import APIRouter, HTTPException

from app.models import JDAnalysisRequest, JDAnalysisResult
from app.modules.resume_gen import JDParser
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=JDAnalysisResult)
async def analyze_jd(request: JDAnalysisRequest):
    """分析 JD"""
    try:
        analysis = await JDParser.parse_async(request.jd_text)
        return analysis
    except Exception as e:
        logger.error(f"JD analysis failed: {e}")
        raise HTTPException(status_code=500, detail="JD analysis failed")
