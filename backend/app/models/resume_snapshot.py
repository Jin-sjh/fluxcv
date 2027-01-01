"""
Resume Snapshot Models
简历快照（变更 resume-snapshot）：请求、响应，以及落盘的快照结构
"""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import ScenarioKey
from .point import ProjectType
from .resume_structure import ResumeModule

TITLE_MAX_CHARS = 100
FIELD_MAX_CHARS = 100  # company, position, channel
ID_MAX_CHARS = 64
JD_TEXT_MAX_CHARS = 10000
MAX_SELECTION_PROJECTS = 50
MAX_POINTS_PER_PROJECT = 200

ResumeStatus = Literal["draft", "submitted", "archived"]


def truncate_id(value: Any) -> str:
    """Ids echoed in error details come from the caller: cap their length."""
    return str(value)[:ID_MAX_CHARS]


def _strip_limited(value: str, limit: int, name: str) -> str:
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{name} 不能超过 {limit} 个字符")
    return value


def _jd_text(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("jd.text 不能为空")
    if len(value) > JD_TEXT_MAX_CHARS:
        raise ValueError(f"jd.text 不能超过 {JD_TEXT_MAX_CHARS} 个字符")
    return value


# ---------------------------------------------------------------- requests

class JDInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = ""
    position: str = ""
    text: str

    @field_validator("company", "position")
    @classmethod
    def _short_fields(cls, value: str) -> str:
        return _strip_limited(value, FIELD_MAX_CHARS, "company/position")

    @field_validator("text")
    @classmethod
    def _text(cls, value: str) -> str:
        return _jd_text(value)


class SelectionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(..., min_length=1, max_length=ID_MAX_CHARS)
    point_ids: List[str] = Field(..., min_length=1, max_length=MAX_POINTS_PER_PROJECT)
    # D10：每点的所选表达（可缺省；未给的点读默认表达）
    expressions: Optional[Dict[str, str]] = None

    @field_validator("point_ids")
    @classmethod
    def _point_id_length(cls, values: List[str]) -> List[str]:
        for value in values:
            if not value or len(value) > ID_MAX_CHARS:
                raise ValueError(f"点 id 不能为空，也不能超过 {ID_MAX_CHARS} 个字符")
        return values


class ResumeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = None
    scenario: Optional[ScenarioKey] = None
    jd: Optional[JDInput] = None
    # 空数组表示空白草稿：只冻结档案模块，没有任何经历模块
    selection: List[SelectionItem] = Field(..., max_length=MAX_SELECTION_PROJECTS)

    @field_validator("title")
    @classmethod
    def _title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _strip_limited(value, TITLE_MAX_CHARS, "title") or None


class JDUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: Optional[str] = None
    position: Optional[str] = None
    text: Optional[str] = None

    @field_validator("company", "position")
    @classmethod
    def _short_fields(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else _strip_limited(value, FIELD_MAX_CHARS, "company/position")

    @field_validator("text")
    @classmethod
    def _text(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else _jd_text(value)


class ResumeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = None
    scenario: Optional[ScenarioKey] = None
    jd: Optional[JDUpdate] = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = _strip_limited(value, TITLE_MAX_CHARS, "title")
        if not value:
            raise ValueError("title 不能为空")
        return value


class SubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: Optional[str] = None
    position: Optional[str] = None
    applied_at: Optional[datetime] = None
    channel: str = ""

    @field_validator("company", "position")
    @classmethod
    def _short_fields(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _strip_limited(value, FIELD_MAX_CHARS, "company/position") or None

    @field_validator("channel")
    @classmethod
    def _channel(cls, value: str) -> str:
        return _strip_limited(value, FIELD_MAX_CHARS, "channel")


# ---------------------------------------------------------------- stored / response

class SnapshotJD(BaseModel):
    company: str = ""
    position: str = ""
    text: str


class AppliedRecord(BaseModel):
    company: str
    position: str
    applied_at: datetime
    channel: str = ""


class SnapshotProject(BaseModel):
    id: str
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType


class SnapshotPoint(BaseModel):
    id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    version: int


class ResumeSnapshot(BaseModel):
    id: str
    title: str
    status: ResumeStatus
    scenario: ScenarioKey
    jd: SnapshotJD
    modules: List[ResumeModule] = Field(default_factory=list)
    markup: Optional[str] = None
    applied_to: Optional[AppliedRecord] = None
    created_at: datetime
    updated_at: datetime


class SummaryJD(BaseModel):
    company: str = ""
    position: str = ""


class ResumeSummary(BaseModel):
    id: str
    title: str
    status: ResumeStatus
    scenario: ScenarioKey
    jd: SummaryJD
    applied_to: Optional[AppliedRecord] = None
    created_at: datetime
    updated_at: datetime


class UnsyncedPoint(BaseModel):
    point_id: str
    project_id: str
    line: str
    reason: Literal["moved", "unavailable"]


class ResumeSyncResult(BaseModel):
    resume: ResumeSnapshot
    unsynced_points: List[UnsyncedPoint] = Field(default_factory=list)
    dropped_modules: List[str] = Field(default_factory=list)
