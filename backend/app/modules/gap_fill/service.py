"""
Gap 补点追问：编排。

追问：读项目和已有点 → 调 LLM → 校验追问。只读。
回答：读项目和已有点 → 调 LLM → 校验草稿（数字必须出自用户的话）→ 一次写入点库（建议态）。
服务端不保存对话；失败时不写点库。
"""

from typing import List, Optional, Tuple

from app.exceptions import PointLibraryException
from app.models import (
    ExperiencePoint,
    GapAnswerRequest,
    GapAnswerResponse,
    GapQuestionsRequest,
    GapQuestionsResponse,
    GapWarning,
    LLMGapAnswer,
    LLMGapQuestions,
    PointCreate,
    Project,
)
from app.modules.gap_fill.prompts import build_answer_messages, build_questions_messages
from app.modules.gap_fill.validation import (
    WARNING_MAX_CHARS,
    clean_drafts,
    clean_follow_up,
    clean_questions,
)
from app.modules.point_library.service import PointLibraryService
from app.modules.resume_selection.llm import call_llm

FALLBACK_FOLLOW_UP = "这些细节我先不记，再具体说说：你实际做了什么、结果怎样、大概有多少（人数、金额、比例、时长都行）？"

library = PointLibraryService()


def _project_context(user_id: str, project_id: str) -> Tuple[Project, List[ExperiencePoint]]:
    """用户 id 不合法抛 400（读点库时校验），项目不存在抛 404；都发生在调用 LLM 之前"""
    projects, points = library.snapshot(user_id)
    for project in projects:
        if project.id == project_id:
            return project, points
    raise PointLibraryException(
        message=f"Project not found: {project_id}", code="PROJECT_NOT_FOUND",
        status_code=404, details={"project_id": project_id},
    )


async def ask(user_id: str, request: GapQuestionsRequest) -> GapQuestionsResponse:
    project, points = _project_context(user_id, request.project_id)
    reply = await call_llm(LLMGapQuestions,
                           build_questions_messages(request.requirement, project, points, request.jd_text),
                           purpose="gap_fill", user_id=user_id)
    return GapQuestionsResponse(requirement=request.requirement, project_id=project.id,
                                questions=clean_questions(reply.questions))


def _need_more(follow_up: str, warnings: List[GapWarning]) -> GapAnswerResponse:
    return GapAnswerResponse(status="need_more", follow_up=follow_up, warnings=warnings)


async def answer(user_id: str, request: GapAnswerRequest) -> GapAnswerResponse:
    project, points = _project_context(user_id, request.project_id)
    reply: LLMGapAnswer = await call_llm(
        LLMGapAnswer,
        build_answer_messages(request.requirement, project, points, request.jd_text,
                              request.history, request.answer),
        purpose="gap_fill", user_id=user_id)
    if not reply.enough:
        return _need_more(clean_follow_up(reply.follow_up), [])

    user_texts = [request.answer] + [turn.answer for turn in request.history]
    drafts, warnings = clean_drafts(reply.points, user_texts)
    created: List[ExperiencePoint] = []
    if drafts:
        # 重复检查在写入时（最新数据）做；LLM 调用期间项目被删会在这里得到 404
        created, skipped = library.add_suggested_points(user_id, [
            PointCreate(project_id=project.id, line=draft.line, tags=draft.tags, actor="ai") for draft in drafts])
        warnings += [GapWarning(code="DUPLICATE_LINE", message=f"与项目里已有的点重复，已跳过：{line}"[:WARNING_MAX_CHARS])
                     for line in skipped]
    elif not warnings:
        warnings.append(GapWarning(code="NO_DRAFTS", message="信息够了，但没有给出补点草稿"))
    if not created:
        return _need_more(FALLBACK_FOLLOW_UP, warnings)
    return GapAnswerResponse(status="proposed", points=created, warnings=warnings)
