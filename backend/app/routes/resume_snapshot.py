"""
Resume Snapshot API Routes
简历快照与投递记录（变更 resume-snapshot）。不调用 LLM。
"""

from typing import Literal, Optional

from fastapi import APIRouter, Query

from app.models import (
    ResumeCreateRequest,
    ResumeSnapshot,
    ResumeSummary,
    ResumeSyncResult,
    ResumeUpdateRequest,
    SubmitRequest,
)
from app.modules.resume_snapshot import service

router = APIRouter()

BASE = "/resumes/{user_id}"


@router.post(BASE, response_model=ResumeSnapshot, status_code=201)
async def create_resume(user_id: str, request: ResumeCreateRequest):
    """冻结所选的点和档案模块，保存为一份草稿简历。"""
    return await service.create(user_id, request)


@router.get(BASE, response_model=list[ResumeSummary])
async def list_resumes(user_id: str, status: Optional[Literal["draft", "submitted", "archived"]] = Query(None)):
    """简历摘要列表，最新保存的在前；可按状态筛选。"""
    return service.list_resumes(user_id, status)


@router.get(BASE + "/{resume_id}", response_model=ResumeSnapshot)
async def get_resume(user_id: str, resume_id: str):
    return service.get(user_id, resume_id)


@router.patch(BASE + "/{resume_id}", response_model=ResumeSnapshot)
async def update_resume(user_id: str, resume_id: str, request: ResumeUpdateRequest):
    """只改标题和 JD，只限草稿。"""
    return service.update(user_id, resume_id, request)


@router.post(BASE + "/{resume_id}/submit", response_model=ResumeSnapshot)
async def submit_resume(user_id: str, resume_id: str, request: Optional[SubmitRequest] = None):
    """标记为已投递；公司和岗位默认取自 JD。"""
    return service.submit(user_id, resume_id, request or SubmitRequest())


@router.post(BASE + "/{resume_id}/archive", response_model=ResumeSnapshot)
async def archive_resume(user_id: str, resume_id: str):
    """标记为已淘汰/归档；之后不能再改，要继续用请复制。"""
    return service.archive(user_id, resume_id)


@router.post(BASE + "/{resume_id}/sync", response_model=ResumeSyncResult)
async def sync_resume(user_id: str, resume_id: str):
    """把草稿里已选的点同步成点库最新；不重新选择，不调用 LLM。"""
    return await service.sync(user_id, resume_id)


@router.post(BASE + "/{resume_id}/copy", response_model=ResumeSnapshot, status_code=201)
async def copy_resume(user_id: str, resume_id: str):
    """复制成一份新草稿（任何状态都可以）。"""
    return service.copy(user_id, resume_id)


@router.delete(BASE + "/{resume_id}")
async def delete_resume(user_id: str, resume_id: str):
    """删除一份简历，不可恢复。"""
    service.delete(user_id, resume_id)
    return {"success": True, "id": resume_id}
