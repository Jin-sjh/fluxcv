"""
按 JD 的两层选择：编排。

流程：简历结构（候选，也负责用户 id 和场景校验）→ 提取 JD 要求 → 第一层选经历
→ 第二层选描述 → 校验并组装。只读：不写任何文件，不保存结果。
"""

from typing import List, Optional

from app.exceptions import ResumeSelectionException
from app.models import (
    LLMPointSelection,
    LLMProjectSelection,
    LLMRequirements,
    ResumeSelection,
)
from app.modules.resume_selection.candidates import build_candidates, number_points
from app.modules.resume_selection.llm import call_llm
from app.modules.resume_selection.prompts import (
    build_point_messages,
    build_project_messages,
    build_requirements_messages,
)
from app.modules.resume_selection.validation import (
    assemble_response,
    clean_requirements,
    validate_points,
    validate_projects,
)
from app.modules.resume_structure.service import build_structure
from app.modules.resume_structure.templates import get_templates

HINT_LOW_POINT_COVERAGE = "LOW_POINT_COVERAGE"
HINT_NOTHING_SELECTED = "NOTHING_SELECTED"
LOW_COVERAGE_MAX_POINTS = 4


async def select(user_id: str, jd_text: str, scenario: Optional[str] = None) -> ResumeSelection:
    structure = await build_structure(user_id, scenario)
    candidates = build_candidates(structure)
    if not candidates.projects:
        raise ResumeSelectionException(
            message=f"No selectable points for scenario {structure.scenario}: "
                    "confirm some points, or switch to a scenario that shows their project types",
            code="NO_CANDIDATE_POINTS", status_code=400,
            details={"scenario": structure.scenario},
        )
    hints: List[str] = []
    if candidates.total_points <= LOW_COVERAGE_MAX_POINTS:
        hints.append(HINT_LOW_POINT_COVERAGE)
    template = get_templates()[structure.scenario]

    extracted = await call_llm(
        LLMRequirements, build_requirements_messages(jd_text), user_id=user_id
    )
    requirements, warnings = clean_requirements(extracted.requirements)

    layer1 = await call_llm(
        LLMProjectSelection,
        build_project_messages(requirements, candidates, template),
        user_id=user_id,
    )
    picks, layer1_warnings = validate_projects(layer1.selected, candidates)
    warnings += layer1_warnings
    if not picks:
        hints.append(HINT_NOTHING_SELECTED)
        return assemble_response(user_id, structure.scenario, structure.scenario_source,
                                 requirements, [], {}, hints, warnings)

    selected = [project for project, _ in picks]
    refs = number_points(selected)
    layer2 = await call_llm(
        LLMPointSelection,
        build_point_messages(requirements, selected, refs, template),
        user_id=user_id,
    )
    kept, layer2_warnings = validate_points(layer2.projects, picks, refs, requirements)
    warnings += layer2_warnings
    return assemble_response(user_id, structure.scenario, structure.scenario_source,
                             requirements, picks, kept, hints, warnings)
