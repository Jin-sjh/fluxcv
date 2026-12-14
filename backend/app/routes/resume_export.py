"""
Resume Export API Routes
把简历快照导出成协议文本或纯文本（变更 resume-markup）。只读，不调用 LLM。
"""

from fastapi import APIRouter, Query

from app.models import ExportFormat, ResumeExport
from app.modules.resume_export.render import render
from app.modules.resume_snapshot import service

router = APIRouter()


@router.get("/resumes/{user_id}/{resume_id}/export", response_model=ResumeExport)
async def export_resume(user_id: str, resume_id: str, format: ExportFormat = Query(...)):
    """由已保存的简历快照现生成文本：`markup` 是类 Markdown 协议文本，`text` 是不带记号的纯文本。"""
    snapshot = service.get(user_id, resume_id)
    return ResumeExport(resume_id=snapshot.id, format=format, content=render(snapshot, format))
