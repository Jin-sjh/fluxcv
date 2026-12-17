"""
Resume Export Models
简历导出（变更 resume-markup）与源码读写（变更 resume-editor）
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExportFormat = Literal["markup", "text"]
SOURCE_MAX_CHARS = 100000


class ResumeExport(BaseModel):
    resume_id: str
    format: ExportFormat
    content: str


class ResumeSource(BaseModel):
    resume_id: str
    content: str


class ResumeSourceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(..., max_length=SOURCE_MAX_CHARS)
