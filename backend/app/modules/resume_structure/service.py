"""
Resume Structure Service
按场景模板把档案和点库组装成有序的简历模块。只读，不调用 LLM。
"""

from typing import Any, Dict, List, Optional, Tuple

from app.database import validate_user_id
from app.exceptions import ResumeStructureException
from app.models import (
    ExperiencePoint,
    Project,
    ResumeModule,
    ResumeStructure,
    ScenarioTemplate,
    UserProfile,
)
from app.models.resume_structure import EXPERIENCE_MODULES
from app.modules.data_entry import ProfileService
from app.modules.point_library import PointLibraryService
from app.modules.resume_structure.templates import get_templates
from app.modules.resume_structure.timeline import sort_by_time

# 进简历的点：已确认和已锁定。草稿未写完，suggested 未被用户接受，archived 不参与拼接。
USABLE_STATUSES = {"confirmed", "locked"}
HINT_POINT_LIBRARY_EMPTY = "POINT_LIBRARY_EMPTY"


def _strings(values: List[str]) -> List[str]:
    return [v for v in values if isinstance(v, str) and v.strip()]


def _profile_content(key: str, profile: UserProfile, template: ScenarioTemplate) -> Any:
    """返回模块内容；模块为空时返回 None。"""
    if key == "basic_info":
        basic = profile.basic_info.model_dump()
        return basic if any((v or "").strip() for v in basic.values()) else None
    if key == "job_intention":
        intention = {"positions": _strings(profile.job_intention.positions),
                     "cities": _strings(profile.job_intention.cities)}
        return intention if intention["positions"] or intention["cities"] else None
    if key == "self_evaluation":
        text = profile.self_evaluation.strip()
        return text or None
    if key == "education":
        drop = {k for k, keep in (("courses", template.education_detail.courses),
                                  ("ranking", template.education_detail.ranking)) if not keep}
        entries = [{k: v for k, v in e.model_dump().items() if k not in drop} for e in profile.education]
        return entries or None
    if key == "skills":
        return _strings(profile.skills) or None
    if key == "honors":
        return _strings(profile.honors) or None
    if key == "certificates":
        return [c.model_dump() for c in profile.certificates if c.name.strip()] or None
    raise ValueError(f"unknown profile module {key}")


def _experience_entries(projects: List[Project], points: List[ExperiencePoint],
                        template: ScenarioTemplate) -> Dict[str, List[dict]]:
    usable: Dict[str, List[ExperiencePoint]] = {}
    for point in points:
        if point.status in USABLE_STATUSES:
            usable.setdefault(point.project_id, []).append(point)

    by_module: Dict[str, List[Project]] = {}
    for project in projects:
        module = template.type_mapping.get(project.type)
        if module and usable.get(project.id):
            by_module.setdefault(module, []).append(project)

    return {
        module: [
            {"project": p.model_dump(mode="json"),
             "points": [pt.model_dump(mode="json") for pt in usable[p.id]]}
            for p in sort_by_time(items, lambda p: p.time)
        ]
        for module, items in by_module.items()
    }


def assemble(profile: UserProfile, projects: List[Project], points: List[ExperiencePoint],
             template: ScenarioTemplate) -> Tuple[List[ResumeModule], List[str]]:
    """按模板顺序组装模块，去掉空模块；返回 (模块, 提示)。"""
    experiences = _experience_entries(projects, points, template)
    modules: List[ResumeModule] = []
    for spec in template.modules:
        if spec.key in EXPERIENCE_MODULES:
            content = experiences.get(spec.key)
        else:
            content = _profile_content(spec.key, profile, template)
        if content:
            modules.append(ResumeModule(key=spec.key, title=spec.title, content=content))
    hints = [] if projects else [HINT_POINT_LIBRARY_EMPTY]
    return modules, hints


async def build_structure(user_id: str, scenario: Optional[str] = None) -> ResumeStructure:
    """校验用户 id → 决定场景 → 读一次档案和一次点库 → 组装。不写任何文件。"""
    validate_user_id(user_id)
    profile = await ProfileService.get_profile(user_id) or UserProfile(user_id=user_id)
    if scenario:
        source = "request"
    elif profile.default_scenario:
        scenario, source = profile.default_scenario, "default"
    else:
        raise ResumeStructureException(
            message="No scenario given and the profile has no default scenario",
            code="SCENARIO_REQUIRED",
            details={"user_id": user_id},
        )
    projects, points = PointLibraryService().snapshot(user_id)
    modules, hints = assemble(profile, projects, points, get_templates()[scenario])
    return ResumeStructure(user_id=user_id, scenario=scenario, scenario_source=source,
                           modules=modules, hints=hints)
