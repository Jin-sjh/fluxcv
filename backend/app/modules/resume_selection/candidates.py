"""
候选整理与别名。

候选直接取自简历结构接口为该场景整理好的经历模块（已确认/已锁定的点，
空项目已去掉，项目按时间倒序）。LLM 只看到别名 p1…、q1…，后端保留
别名到真实对象的映射，这样"不在映射里"就是明确的校验结果。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.models import ResumeStructure
from app.models.resume_structure import EXPERIENCE_MODULES


@dataclass
class CandidateProject:
    alias: str
    module_key: str
    module_title: str
    project: dict
    points: List[dict] = field(default_factory=list)


@dataclass
class PointRef:
    alias: str
    project_alias: str
    point: dict


@dataclass
class CandidateSet:
    projects: List[CandidateProject] = field(default_factory=list)

    @property
    def total_points(self) -> int:
        return sum(len(p.points) for p in self.projects)

    def by_alias(self, alias: object) -> Optional[CandidateProject]:
        return self._index().get(alias) if isinstance(alias, str) else None

    def _index(self) -> Dict[str, CandidateProject]:
        return {p.alias: p for p in self.projects}


def build_candidates(structure: ResumeStructure) -> CandidateSet:
    """按简历结构里经历模块的顺序（即模板顺序）和模块内的时间倒序编号 p1、p2……"""
    projects: List[CandidateProject] = []
    for module in structure.modules:
        if module.key not in EXPERIENCE_MODULES:
            continue
        for entry in module.content:
            projects.append(CandidateProject(
                alias=f"p{len(projects) + 1}",
                module_key=module.key,
                module_title=module.title,
                project=entry["project"],
                points=list(entry["points"]),
            ))
    return CandidateSet(projects=projects)


def number_points(selected: List[CandidateProject]) -> List[PointRef]:
    """给入选项目的点全局编号 q1、q2……（全局唯一，才能检出"点属于别的项目"）"""
    refs: List[PointRef] = []
    for project in selected:
        for point in project.points:
            refs.append(PointRef(alias=f"q{len(refs) + 1}", project_alias=project.alias, point=point))
    return refs
