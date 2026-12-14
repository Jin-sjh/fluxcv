"""
Resume Export Models
简历导出（变更 resume-markup）
"""

from typing import Literal

from pydantic import BaseModel

ExportFormat = Literal["markup", "text"]


class ResumeExport(BaseModel):
    resume_id: str
    format: ExportFormat
    content: str
