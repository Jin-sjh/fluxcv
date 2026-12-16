"""
Experience Structure Models
Import extraction (change workspace-ai): request, response and lenient LLM output model.
"""

from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .point import ProjectType

EXPERIENCE_RAW_MAX_CHARS = 10000
EXPERIENCE_POINTS_MAX = 10
EXPERIENCE_LINE_MAX_CHARS = 2000
EXPERIENCE_TAGS_MAX = 5
EXPERIENCE_TAG_MAX_CHARS = 20
EXPERIENCE_METRIC_MAX_CHARS = 100


class ExperienceStructureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_input: str

    @field_validator("raw_input")
    @classmethod
    def _raw_input(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("raw_input 不能为空")
        if len(value) > EXPERIENCE_RAW_MAX_CHARS:
            raise ValueError(f"raw_input 不能超过 {EXPERIENCE_RAW_MAX_CHARS} 个字符")
        return value


class ExperienceDraftProject(BaseModel):
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType = "other"


class ExperienceDraftPoint(BaseModel):
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None


class ExperienceStructureResponse(BaseModel):
    project: ExperienceDraftProject
    points: List[ExperienceDraftPoint] = Field(default_factory=list)


class LLMExperienceDraft(BaseModel):
    """Lenient container: bad items are dropped during cleaning, not by the gateway."""

    project: Any = None
    points: List[Any] = Field(default_factory=list)

    @field_validator("points", mode="before")
    @classmethod
    def _points_null_is_empty(cls, value):  # LLMs often write null for absent lists
        return [] if value is None else value
