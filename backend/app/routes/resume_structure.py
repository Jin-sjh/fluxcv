"""
Resume Structure API Routes
场景模板与简历结构（变更 resume-structure）
"""

from typing import List, Optional

from fastapi import APIRouter

from app.models import ResumeStructure, ScenarioKey, ScenarioTemplate
from app.modules.resume_structure.service import build_structure
from app.modules.resume_structure.templates import get_templates

router = APIRouter()
# Open routes (no admin token): see app/routes/__init__.py.
public_router = APIRouter()


@public_router.get("/scenarios", response_model=List[ScenarioTemplate])
async def list_scenarios():
    """列出实习、校招、社招三种场景模板"""
    return list(get_templates().values())


@router.get("/resume-structure/{user_id}", response_model=ResumeStructure)
async def get_resume_structure(user_id: str, scenario: Optional[ScenarioKey] = None):
    """按场景组装简历模块；不传场景时用档案的默认场景。只读。"""
    return await build_structure(user_id, scenario)
