"""
Resume Generation API Routes
模块二：JD匹配与简历生成 API
"""

from fastapi import APIRouter
from .jd import router as jd_router
from .match import router as match_router
from .resume import router as resume_router
from .gap import router as gap_router

resume_gen_router = APIRouter()

resume_gen_router.include_router(jd_router, prefix="/jd", tags=["resume-gen-jd"])
resume_gen_router.include_router(match_router, prefix="/match", tags=["resume-gen-match"])
resume_gen_router.include_router(resume_router, prefix="/resume", tags=["resume-gen-resume"])
resume_gen_router.include_router(gap_router, prefix="/gap", tags=["resume-gen-gap"])
