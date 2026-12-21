"""
Resume Export API Routes
把简历快照导出成源码或纯文本、读写快照源码（变更 resume-markup、resume-editor）。不调用 LLM。
"""

from fastapi import APIRouter, Depends, Query

from app.models import ExportFormat, ResumeExport, ResumeSource, ResumeSourceUpdate
from app.modules.resume_export.render import render, render_markup
from app.modules.resume_snapshot import service
from app.security import ensure_own_identity, require_current_user

router = APIRouter()


@router.get("/resumes/{user_id}/{resume_id}/export", response_model=ResumeExport)
async def export_resume(user_id: str, resume_id: str, format: ExportFormat = Query(...), identity: dict = Depends(require_current_user)):
    """由已保存的简历快照导出：`markup` 是简历源码，`text` 是不带记号的纯文本。"""
    ensure_own_identity(user_id, identity)
    snapshot = service.get(user_id, resume_id)
    return ResumeExport(resume_id=snapshot.id, format=format, content=render(snapshot, format))


@router.get("/resumes/{user_id}/{resume_id}/source", response_model=ResumeSource)
async def get_resume_source(user_id: str, resume_id: str, identity: dict = Depends(require_current_user)):
    """读取源码：保存过源码（`markup` 非 null）返回保存内容，否则由快照模块生成。只读。"""
    ensure_own_identity(user_id, identity)
    snapshot = service.get(user_id, resume_id)
    return ResumeSource(resume_id=snapshot.id, content=render_markup(snapshot))


@router.put("/resumes/{user_id}/{resume_id}/source", response_model=ResumeSource)
async def save_resume_source(user_id: str, resume_id: str, request: ResumeSourceUpdate, identity: dict = Depends(require_current_user)):
    """保存草稿快照的源码；非草稿只读，不修改 modules、点库和档案。"""
    ensure_own_identity(user_id, identity)
    snapshot = service.save_source(user_id, resume_id, request.content)
    return ResumeSource(resume_id=snapshot.id, content=request.content)
