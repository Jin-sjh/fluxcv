"""
Base Data Models
模块一：数据录入系统核心模型
"""

from pydantic import BaseModel, Field, field_validator
from typing import List, Literal, Optional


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


class UserProfile(BaseModel):
    """用户档案（统一格式）"""
    user_id: str = Field(..., description="用户ID")
    basic_info: BasicInfo = Field(default_factory=BasicInfo, description="基本信息")
    education: List[Education] = Field(default_factory=list, description="教育经历")
    honors: List[str] = Field(default_factory=list, description="荣誉奖项")
    skills: List[str] = Field(default_factory=list, description="技能列表")
    job_intention: JobIntention = Field(default_factory=JobIntention, description="求职意向")
    certificates: List[Certificate] = Field(default_factory=list, description="证书与语言")
    self_evaluation: str = Field(default="", description="自我评价/职业概述")
    default_scenario: Optional[ScenarioKey] = Field(default=None, description="默认场景")
    created_at: Optional[str] = Field(default=None, description="创建时间")
    updated_at: Optional[str] = Field(default=None, description="更新时间")
