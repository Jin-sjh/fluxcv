"""
Resume Generation Models
模块二：简历生成相关模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime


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
    name: Optional[str] = ""
    contact: Optional[dict] = None
    education: List[dict] = Field(default_factory=list)
    experiences: List[ResumeExperience] = Field(default_factory=list)
    honors: Optional[List[str]] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    match_score: Optional[int] = 0
    highlights: Optional[List[str]] = Field(default_factory=list)
    generated_at: Optional[str] = None
    
    def get_name(self) -> str:
        if self.basic_info:
            return self.basic_info.name
        return self.name or ""
    
    def get_phone(self) -> str:
        if self.basic_info:
            return self.basic_info.phone
        if self.contact:
            return self.contact.get("phone", "")
        return ""
    
    def get_email(self) -> str:
        if self.basic_info:
            return self.basic_info.email
        if self.contact:
            return self.contact.get("email", "")
        return ""


class ResumeGenerateRequest(BaseModel):
    """Resume generation request"""
    user_id: str
    jd_text: str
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
