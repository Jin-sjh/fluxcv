"""
Gap Fill API Routes
Gap 补点追问（变更 gap-fill）：对没被点库覆盖的 JD 要求追问，并把回答整理成建议态的补点。
两个接口都调用 LLM；服务端不保存对话，多轮由前端带着历史再调。
"""

from fastapi import APIRouter

from app.models import (
    GapAnswerRequest,
    GapAnswerResponse,
    GapQuestionsRequest,
    GapQuestionsResponse,
)
from app.modules.gap_fill import service

router = APIRouter()


@router.post("/gap-fill/{user_id}/questions", response_model=GapQuestionsResponse)
async def gap_questions(user_id: str, request: GapQuestionsRequest):
    """针对一条没被覆盖的 JD 要求，给出 2 到 3 个追问。只读，不写点库。"""
    return await service.ask(user_id, request)


@router.post("/gap-fill/{user_id}/answer", response_model=GapAnswerResponse)
async def gap_answer(user_id: str, request: GapAnswerRequest):
    """根据用户的回答（可带之前几轮）判断信息够不够：够就把补点存进点库（suggested、来源 ai），不够就再追问。"""
    return await service.answer(user_id, request)
