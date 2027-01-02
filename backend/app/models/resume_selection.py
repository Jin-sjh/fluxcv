"""
Resume Selection Models
按 JD 的两层选择（变更 two-layer-selection）：请求、响应，以及 LLM 返回内容的模型
"""

from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import ScenarioKey
from .point import ProjectType

JD_TEXT_MAX_CHARS = 10000


class ResumeSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jd_text: str
    scenario: Optional[ScenarioKey] = None

    @field_validator("jd_text")
    @classmethod
    def _jd_text_not_blank_not_long(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("jd_text 不能为空")
        if len(value) > JD_TEXT_MAX_CHARS:
            raise ValueError(f"jd_text 不能超过 {JD_TEXT_MAX_CHARS} 个字符")
        return value


# ---------------------------------------------------------------- response

class SelectionRequirement(BaseModel):
    id: str
    text: str


class SelectedProject(BaseModel):
    id: str
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType


class SelectedAlternative(BaseModel):
    id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    direction: Optional[str] = None
    is_default: bool = False


class SelectedPoint(BaseModel):
    id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    reason: str
    matched_requirements: List[str] = Field(default_factory=list)
    # D9：所选表达（默认表达时为 None）与该点其余表达（带方向），供界面切换
    expression_id: Optional[str] = None
    direction: Optional[str] = None
    alternatives: List[SelectedAlternative] = Field(default_factory=list)


class SelectedProjectEntry(BaseModel):
    project: SelectedProject
    reason: str
    points: List[SelectedPoint] = Field(default_factory=list)


class SelectionModule(BaseModel):
    key: str
    title: str
    projects: List[SelectedProjectEntry] = Field(default_factory=list)


class SelectionWarning(BaseModel):
    code: str
    message: str


class ResumeSelection(BaseModel):
    user_id: str
    scenario: ScenarioKey
    scenario_source: Literal["request", "default"]
    jd_requirements: List[SelectionRequirement] = Field(default_factory=list)
    modules: List[SelectionModule] = Field(default_factory=list)
    uncovered_requirements: List[SelectionRequirement] = Field(default_factory=list)
    hints: List[str] = Field(default_factory=list)
    warnings: List[SelectionWarning] = Field(default_factory=list)


# ---------------------------------------------------------------- what the LLM returns
# Top-level fields are required (a response without them is invalid output).
# List items are received as Any and checked one by one, so one bad item
# drops that item instead of failing the whole response.

class LLMRequirements(BaseModel):
    requirements: List[Any]


class LLMProjectSelection(BaseModel):
    selected: List[Any]


class LLMPointSelection(BaseModel):
    projects: List[Any]


class LLMProjectPick(BaseModel):
    project: str
    reason: str


class LLMPointPick(BaseModel):
    point: str
    expression: Any = None  # D9：宽松声明，由校验函数兜底；缺失/None → 默认表达
    reason: str
    requirements: Any = Field(default_factory=list)  # 不是列表时按空处理，由校验函数负责


class LLMProjectPoints(BaseModel):
    project: str
    points: List[Any]
