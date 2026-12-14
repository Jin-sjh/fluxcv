"""
Resume Structure API Routes
场景模板与简历结构（变更 resume-structure）
"""

from typing import List

from fastapi import APIRouter

from app.models import ScenarioTemplate
from app.modules.resume_structure.templates import get_templates

router = APIRouter()


@router.get("/scenarios", response_model=List[ScenarioTemplate])
async def list_scenarios():
    """列出实习、校招、社招三种场景模板"""
    return list(get_templates().values())
