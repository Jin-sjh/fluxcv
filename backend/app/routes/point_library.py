"""
Point Library API Routes
经历点库 API：项目、经历点、状态、历史、回滚

All handlers are `async def` on purpose: the service does synchronous read-modify-write per call,
and running on the event loop (not FastAPI's thread pool) keeps one user's writes from interleaving.
Project routes are registered before `/{user_id}/{point_id}` so "projects" is never read as a point id.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends

from app.models import (
    ExperiencePoint,
    MigrationResult,
    PointCreate,
    PointUpdate,
    PointVersion,
    Project,
    ProjectCreate,
    ProjectUpdate,
    RollbackRequest,
    StatusChange,
)
from app.models.point import Actor, PointStatus
from app.modules.point_library import PointLibraryService
from app.modules.point_library.migration import migrate_experiences
from app.security import ensure_own_identity, require_current_user

router = APIRouter()
service = PointLibraryService()


# ---------------------------------------------------------------- projects

@router.get("/{user_id}/projects", response_model=List[Project])
async def list_projects(user_id: str, identity: dict = Depends(require_current_user)):
    """列出用户的项目"""
    ensure_own_identity(user_id, identity)
    return service.list_projects(user_id)


@router.post("/{user_id}/projects", response_model=Project)
async def create_project(user_id: str, request: ProjectCreate, identity: dict = Depends(require_current_user)):
    """新建项目"""
    ensure_own_identity(user_id, identity)
    return service.create_project(user_id, request)


@router.patch("/{user_id}/projects/{project_id}", response_model=Project)
async def update_project(user_id: str, project_id: str, request: ProjectUpdate, identity: dict = Depends(require_current_user)):
    """修改项目"""
    ensure_own_identity(user_id, identity)
    return service.update_project(user_id, project_id, request)


@router.delete("/{user_id}/projects/{project_id}")
async def delete_project(user_id: str, project_id: str, identity: dict = Depends(require_current_user)):
    """删除项目；项目下还有点时返回 409"""
    ensure_own_identity(user_id, identity)
    service.delete_project(user_id, project_id)
    return {"success": True}


# ---------------------------------------------------------------- migration

@router.post("/{user_id}/migrate", response_model=MigrationResult)
async def migrate(user_id: str, identity: dict = Depends(require_current_user)):
    """把旧经历复制进点库（只读旧数据，可重复执行）"""
    ensure_own_identity(user_id, identity)
    return await migrate_experiences(user_id, service)


# ---------------------------------------------------------------- points

@router.get("/{user_id}", response_model=List[ExperiencePoint])
async def list_points(
    user_id: str,
    project_id: Optional[str] = None,
    status: Optional[PointStatus] = None,
    tag: Optional[str] = None,
    identity: dict = Depends(require_current_user),
):
    """列出经历点；不带 status 时不含已归档的点"""
    ensure_own_identity(user_id, identity)
    return service.list_points(user_id, project_id=project_id, status=status, tag=tag)


@router.post("/{user_id}", response_model=ExperiencePoint)
async def create_point(user_id: str, request: PointCreate, identity: dict = Depends(require_current_user)):
    """新建经历点"""
    ensure_own_identity(user_id, identity)
    return service.create_point(user_id, request)


@router.get("/{user_id}/{point_id}", response_model=ExperiencePoint)
async def get_point(user_id: str, point_id: str, identity: dict = Depends(require_current_user)):
    """获取单个经历点"""
    ensure_own_identity(user_id, identity)
    return service.get_point(user_id, point_id)


@router.patch("/{user_id}/{point_id}", response_model=ExperiencePoint)
async def update_point(user_id: str, point_id: str, request: PointUpdate, identity: dict = Depends(require_current_user)):
    """修改经历点内容"""
    ensure_own_identity(user_id, identity)
    return service.update_point(user_id, point_id, request)


@router.delete("/{user_id}/{point_id}")
async def delete_point(user_id: str, point_id: str, identity: dict = Depends(require_current_user), actor: Actor = "human"):
    """删除经历点及其历史（仅限人工）"""
    ensure_own_identity(user_id, identity)
    service.delete_point(user_id, point_id, actor)
    return {"success": True}


@router.post("/{user_id}/{point_id}/status", response_model=ExperiencePoint)
async def change_status(user_id: str, point_id: str, request: StatusChange, identity: dict = Depends(require_current_user)):
    """状态变更：confirm / lock / unlock / archive / restore"""
    ensure_own_identity(user_id, identity)
    return service.change_status(user_id, point_id, request)


@router.get("/{user_id}/{point_id}/history", response_model=List[PointVersion])
async def get_history(user_id: str, point_id: str, identity: dict = Depends(require_current_user)):
    """经历点的历史版本"""
    ensure_own_identity(user_id, identity)
    return service.get_history(user_id, point_id)


@router.post("/{user_id}/{point_id}/rollback", response_model=ExperiencePoint)
async def rollback(user_id: str, point_id: str, request: RollbackRequest, identity: dict = Depends(require_current_user)):
    """回滚到指定历史版本"""
    ensure_own_identity(user_id, identity)
    return service.rollback(user_id, point_id, request)
