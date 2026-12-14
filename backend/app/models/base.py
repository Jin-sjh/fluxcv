"""
Base Data Models
模块一：数据录入系统核心模型
"""

from pydantic import BaseModel, Field, field_validator
from typing import List, Literal, Optional
from datetime import datetime
from enum import Enum


class ExperienceType(str, Enum):
    """经历类型枚举"""
    INTERNSHIP = "internship"
    PROJECT = "project"
    CAMPUS = "campus"
    OTHER = "other"


class StarExperience(BaseModel):
    """STAR structured experience - 结构化经历内容"""
    situation: str = Field(default="", description="背景/情境")
    task: str = Field(default="", description="任务/目标")
    action: str = Field(default="", description="行动/措施")
    result: str = Field(default="", description="结果/成果")
    tags: List[str] = Field(default_factory=list, description="技能标签")


ScenarioKey = Literal["internship", "campus_recruit", "social_recruit"]


class JobIntention(BaseModel):
    """求职意向"""
    positions: List[str] = Field(default_factory=list, description="意向岗位")
    cities: List[str] = Field(default_factory=list, description="意向城市")


class Certificate(BaseModel):
    """证书与语言"""
    name: str = Field(..., description="名称，如 英语六级")
    detail: str = Field(default="", description="成绩或等级，可为空")

    @field_validator("detail", mode="before")
    @classmethod
    def _none_is_empty(cls, value):
        return "" if value is None else value


class BasicInfo(BaseModel):
    """基本信息（嵌套结构）"""
    name: str = Field(default="", description="姓名")
    phone: str = Field(default="", description="电话")
    email: str = Field(default="", description="邮箱")


class Education(BaseModel):
    """教育经历"""
    school: str = Field(default="", description="学校")
    major: str = Field(default="", description="专业")
    degree: str = Field(default="", description="学位")
    time: str = Field(default="", description="时间")
    gpa: Optional[str] = Field(default=None, description="GPA（可选）")
    courses: List[str] = Field(default_factory=list, description="主修课程")
    ranking: str = Field(default="", description="排名，如 前 10%")


class Experience(BaseModel):
    """用户经历条目（统一格式）"""
    id: str = Field(default="", description="经历唯一ID")
    type: str = Field(default="", description="经历类型：internship/project/campus/other")
    company: str = Field(default="", description="公司/组织")
    role: str = Field(default="", description="角色/职位")
    time: str = Field(default="", description="时间")
    raw_input: str = Field(default="", description="用户原始输入")
    description: str = Field(default="", description="简化描述（前端兼容）")
    star: Optional[StarExperience] = Field(default=None, description="STAR结构化内容")
    tags: List[str] = Field(default_factory=list, description="技能标签")


class UserProfile(BaseModel):
    """用户档案（统一格式）"""
    user_id: str = Field(..., description="用户ID")
    basic_info: BasicInfo = Field(default_factory=BasicInfo, description="基本信息")
    education: List[Education] = Field(default_factory=list, description="教育经历")
    experiences: List[Experience] = Field(default_factory=list, description="工作/项目经历")
    honors: List[str] = Field(default_factory=list, description="荣誉奖项")
    skills: List[str] = Field(default_factory=list, description="技能列表")
    job_intention: JobIntention = Field(default_factory=JobIntention, description="求职意向")
    certificates: List[Certificate] = Field(default_factory=list, description="证书与语言")
    self_evaluation: str = Field(default="", description="自我评价/职业概述")
    default_scenario: Optional[ScenarioKey] = Field(default=None, description="默认场景")
    created_at: Optional[str] = Field(default=None, description="创建时间")
    updated_at: Optional[str] = Field(default=None, description="更新时间")
