"""
Experience Point Library Models
经历点库：项目、经历点、历史版本及请求模型
"""

import uuid
from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.db.point_expressions import synthesize_default_expression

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
    created_at: datetime
    updated_at: datetime


class PointExpression(BaseModel):
    """经历点的一条表达（D1）：面向某方向的 line/tags/metric 组合。

    一个点可以有多条表达共存，其中恰好一条 is_default；
    点级 line/tags/metric 是默认表达的镜像。
    """
    id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    direction: Optional[str] = None
    is_default: bool = False
    source: PointSource
    created_at: datetime

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("expression id must not be blank")
        return v

    @field_validator("line")
    @classmethod
    def _line(cls, v: str) -> str:
        return _clean_line(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return _clean_tags(v)


class ExperiencePoint(BaseModel):
    """原子经历点：一行描述 + 标签 + 可选量化结果。

    line/tags/metric 是默认表达（is_default=True 的表达式）的镜像，
    由模型校验器从默认表达派生；expressions 缺省时（旧形状）
    自动合成一条默认表达，保持向后兼容。
    """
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
    expressions: Optional[List[PointExpression]] = None

    @model_validator(mode="before")
    @classmethod
    def _synthesize_default_expression(cls, data):
        if not isinstance(data, dict) or data.get("expressions") is not None:
            return data
        # 旧形状兼容：按 D6 合成一条默认表达（app.db.point_expressions 仅依赖标准库，无环）
        expr = synthesize_default_expression(
            data.get("line"), data.get("tags") or [], data.get("metric")
        )
        expr["source"] = data.get("source", "human")
        if data.get("created_at"):
            expr["created_at"] = data["created_at"]
        data["expressions"] = [expr]
        return data

    @model_validator(mode="after")
    def _mirror_default_expression(self):
        defaults = [e for e in self.expressions if e.is_default]
        if len(defaults) != 1:
            raise ValueError("point must have exactly one default expression")
        default = defaults[0]
        # 表达列表按 created_at 排序（平局按 id 字典序），与规格一致（幂等：已排序时不变）
        self.expressions = sorted(
            self.expressions,
            key=lambda e: (e.created_at, e.id),
        )
        # 点级 line/tags/metric 是默认表达镜像，无条件从（已校验的）默认表达派生
        self.line = default.line
        self.tags = list(default.tags)
        self.metric = default.metric
        return self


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
    """PointCreate 语义 = 创建点并写入唯一默认表达（D1）。

    expressions 由 line/tags/metric 派生：一条 is_default=True 的表达，
    source 跟随 actor（人工创建 → human，AI 创建 → ai）。
    """
    project_id: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    status: Optional[CreatableStatus] = None
    actor: Actor = "human"
    expressions: Optional[List[PointExpression]] = None

    @field_validator("line")
    @classmethod
    def _line(cls, v):
        return _clean_line(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return _clean_tags(v)

    @model_validator(mode="after")
    def _derive_default_expression(self):
        self.expressions = [
            PointExpression(
                id=str(uuid.uuid4()),
                line=self.line,
                tags=list(self.tags or []),
                metric=self.metric,
                direction=None,
                is_default=True,
                source=self.actor,
                created_at=datetime.now(timezone.utc),
            )
        ]
        return self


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
