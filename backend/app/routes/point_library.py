"""
Point Library API Routes
经历点库 API：项目、经历点、状态、历史、回滚

All handlers are `async def` on purpose: the service does synchronous read-modify-write per call,
and running on the event loop (not FastAPI's thread pool) keeps one user's writes from interleaving.
Project routes are registered before `/{user_id}/{point_id}` so "projects" is never read as a point id.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.models import (
    ExperiencePoint,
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
from app.security import ensure_own_identity, require_current_user

router = APIRouter()
service = PointLibraryService()

# D4：软参考方向集——只供建议渲染，不参与校验、不强制
REFERENCE_DIRECTIONS = ["AI 应用", "大模型·LLM", "前端·Web", "AI Infra", "后端·全栈", "数据·算法"]


class ExpressionAddRequest(BaseModel):
    """追加一条非默认表达（共存，不替换）"""
    line: Optional[str] = None
    tags: List[str] = []
    metric: Optional[str] = None
    direction: Optional[str] = None


class ExpressionPatchRequest(BaseModel):
    """设默认 / 改方向：二者互斥，`is_default` 为真时优先（本次请求忽略 direction）"""
    is_default: Optional[bool] = None
    direction: Optional[str] = None


@router.get("/directions")
async def reference_directions():
    """软参考方向集（只读常量；不参与校验）"""
    return {"directions": list(REFERENCE_DIRECTIONS)}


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


@router.delete("/{user_id}/{point_id}/expressions/{expression_id}", response_model=ExperiencePoint)
async def delete_expression(user_id: str, point_id: str, expression_id: str, identity: dict = Depends(require_current_user)):
    """删除一条表达（仅剩一条时拒绝：LAST_EXPRESSION）"""
    ensure_own_identity(user_id, identity)
    return service.delete_expression(user_id, point_id, expression_id, "human")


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


# ---------------------------------------------------------------- expressions

@router.post("/{user_id}/{point_id}/expressions", response_model=ExperiencePoint)
async def add_expression(user_id: str, point_id: str, request: ExpressionAddRequest, identity: dict = Depends(require_current_user)):
    """为点追加一条非默认表达（共存，不替换）"""
    ensure_own_identity(user_id, identity)
    return service.add_expression(user_id, point_id, request.model_dump(), "human")


@router.patch("/{user_id}/{point_id}/expressions/{expression_id}", response_model=ExperiencePoint)
async def patch_expression(user_id: str, point_id: str, expression_id: str, request: ExpressionPatchRequest, identity: dict = Depends(require_current_user)):
    """设默认（is_default）或改方向（direction）"""
    ensure_own_identity(user_id, identity)
    if request.is_default:
        return service.set_default_expression(user_id, point_id, expression_id, "human")
    if request.model_fields_set & {"direction"}:
        return service.set_expression_direction(user_id, point_id, expression_id, request.direction, "human")
    from fastapi import HTTPException
    raise HTTPException(status_code=422, detail="Nothing to change: provide is_default or direction")
