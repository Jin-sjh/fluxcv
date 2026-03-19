"""
Resume Generation Models
模块二：简历生成相关模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from app.models.base import Education, UserProfile


class ResumeExperience(BaseModel):
    """Resume experience entry"""
    type: Optional[str] = ""
    company: str = ""
    role: str = ""
    time: str = ""
    description: Optional[str] = ""
    bullets: List[str] = Field(default_factory=list)
    tags: Optional[List[str]] = Field(default_factory=list)


class ResumeBasicInfo(BaseModel):
    """Resume basic info"""
    name: str = ""
    phone: str = ""
    email: str = ""


class ResumeContent(BaseModel):
    """Generated resume content"""
    basic_info: Optional[ResumeBasicInfo] = None
    education: List[Education] = Field(default_factory=list)
    experiences: List[ResumeExperience] = Field(default_factory=list)
    honors: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    match_score: int = Field(default=0, ge=0, le=100)
    highlights: List[str] = Field(default_factory=list)
    generated_at: str = Field(default_factory=lambda: datetime.now().isoformat())

    def get_name(self) -> str:
        if self.basic_info:
            return self.basic_info.name
        return ""

    def get_phone(self) -> str:
        if self.basic_info:
            return self.basic_info.phone
        return ""

    def get_email(self) -> str:
        if self.basic_info:
            return self.basic_info.email
        return ""


class ResumeGenerateRequest(BaseModel):
    """Resume generation request"""
    user_id: str
    jd_text: str
    profile: Optional[UserProfile] = None  # 允许前端直接传递profile
    template: Optional[str] = "standard"


class ResumeExportRequest(BaseModel):
    """Resume export request"""
    content: ResumeContent
    format: str = "pdf"
    user_id: Optional[str] = None


class ResumeGenerateResponse(BaseModel):
    """Resume generation response"""
    resume: ResumeContent
    suggestions: List[str]
