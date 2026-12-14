"""
Resume Selection API Routes
按 JD 的两层选择（变更 two-layer-selection）
"""

from fastapi import APIRouter

from app.models import ResumeSelection, ResumeSelectionRequest
from app.modules.resume_selection.service import select

router = APIRouter()


@router.post("/resume-selection/{user_id}", response_model=ResumeSelection)
async def select_for_jd(user_id: str, request: ResumeSelectionRequest):
    """按 JD 先选经历、再选描述，带命中理由，并列出没被覆盖的 JD 要求。
    会调用 LLM（约 3 次）；只读，不保存结果。"""
    return await select(user_id, request.jd_text, request.scenario)
