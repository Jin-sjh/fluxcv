"""
Experience Point Library Models
经历点库：项目、经历点、历史版本及请求模型
"""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

ProjectType = Literal["internship", "work", "project", "campus", "research", "other"]
PointStatus = Literal["draft", "suggested", "confirmed", "locked", "archived"]
PointSource = Literal["ai", "human", "ai_edited_by_human"]
Actor = Literal["human", "ai"]
CreatableStatus = Literal["draft", "confirmed", "locked"]
StatusAction = Literal["confirm", "lock", "unlock", "archive", "restore"]


def _clean_line(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if not value:
        raise ValueError("line must not be blank")
    return value


def _clean_tags(value: Optional[List[str]]) -> Optional[List[str]]:
    if value is None:
        return None
    seen: List[str] = []
    for tag in value:
        tag = tag.strip()
        if tag and tag not in seen:
            seen.append(tag)
    return seen


class Project(BaseModel):
    """项目：一个项目包含多个经历点"""
    id: str
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType = "project"
    source_experience_id: Optional[str] = Field(default=None, description="迁移来源的旧经历 id")
    created_at: datetime
    updated_at: datetime


class ExperiencePoint(BaseModel):
    """原子经历点：一行描述 + 标签 + 可选量化结果"""
    id: str
    project_id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    status: PointStatus
    source: PointSource
    version: int
    updated_by: Actor
    created_at: datetime
    updated_at: datetime
    archived_from: Optional[PointStatus] = Field(default=None, description="归档前的状态，恢复时使用")


class PointVersion(BaseModel):
    """经历点的一个历史版本（写入后的完整快照）"""
    version: int
    snapshot: ExperiencePoint
    actor: Actor
    action: str
    at: datetime


class ProjectCreate(BaseModel):
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType = "project"

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be blank")
        return v


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    organization: Optional[str] = None
    role: Optional[str] = None
    time: Optional[str] = None
    type: Optional[ProjectType] = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if not v:
            raise ValueError("name must not be blank")
        return v


class PointCreate(BaseModel):
    project_id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    status: Optional[CreatableStatus] = None
    actor: Actor = "human"

    @field_validator("line")
    @classmethod
    def _line(cls, v):
        return _clean_line(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return _clean_tags(v)


class PointUpdate(BaseModel):
    """只修改提交了的字段；metric 显式传 null 表示清空"""
    project_id: Optional[str] = None
    line: Optional[str] = None
    tags: Optional[List[str]] = None
    metric: Optional[str] = None
    actor: Actor = "human"
    expected_version: Optional[int] = None

    @field_validator("line")
    @classmethod
    def _line(cls, v):
        return _clean_line(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return _clean_tags(v)


class StatusChange(BaseModel):
    action: StatusAction
    actor: Actor = "human"
    expected_version: Optional[int] = None


class RollbackRequest(BaseModel):
    version: int = Field(..., ge=1)
    actor: Actor = "human"
    expected_version: Optional[int] = None


class MigrationResult(BaseModel):
    projects_created: int
    points_created: int
    skipped_experiences: int
