"""
Resume Structure Models
场景模板与简历结构（变更 resume-structure）
"""

from typing import Any, Dict, List, Literal, Optional, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .base import ScenarioKey
from .point import ProjectType

ModuleKey = Literal[
    "basic_info", "job_intention", "self_evaluation", "education",
    "internship_experience", "work_experience", "project_experience",
    "campus_experience", "research_experience", "other_experience",
    "skills", "certificates", "honors",
]
EXPERIENCE_MODULES = {
    "internship_experience", "work_experience", "project_experience",
    "campus_experience", "research_experience", "other_experience",
}


class ModuleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: ModuleKey
    title: str


class EducationDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    courses: bool = False
    ranking: bool = False


class ModuleGuidance(BaseModel):
    """给选择提示词的软建议，用户可以超出。"""
    model_config = ConfigDict(extra="forbid")

    entries: str = Field(..., description="经历段数，如 2-4")
    bullets: str = Field(..., description="每段描述条数，如 3-5")
    focus: str = ""


class ScenarioTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: ScenarioKey
    name: str
    modules: List[ModuleSpec]
    type_mapping: Dict[ProjectType, Optional[ModuleKey]]
    education_detail: EducationDetail = Field(default_factory=EducationDetail)
    guidance: Dict[ModuleKey, ModuleGuidance] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_consistency(self):
        order = [m.key for m in self.modules]
        dup = sorted({k for k in order if order.count(k) > 1})
        if dup:
            raise ValueError(f"模板 {self.key} 的模块顺序有重复的键：{', '.join(dup)}")
        missing = [t for t in get_args(ProjectType) if t not in self.type_mapping]
        if missing:
            raise ValueError(f"模板 {self.key} 缺少类型映射：{', '.join(missing)}")
        for project_type, module in self.type_mapping.items():
            if module is None:
                continue
            if module not in EXPERIENCE_MODULES:
                raise ValueError(f"模板 {self.key} 把 {project_type} 映射到非经历模块 {module}")
            if module not in order:
                raise ValueError(f"模板 {self.key} 把 {project_type} 映射到 {module}，但模块顺序里没有 {module}")
        for module in self.guidance:
            if module not in order:
                raise ValueError(f"模板 {self.key} 的建议里有模块顺序之外的 {module}")
        return self


class ResumeModule(BaseModel):
    key: ModuleKey
    title: str
    content: Any


class ResumeStructure(BaseModel):
    user_id: str
    scenario: ScenarioKey
    scenario_source: Literal["request", "default"]
    modules: List[ResumeModule] = Field(default_factory=list)
    hints: List[str] = Field(default_factory=list)
