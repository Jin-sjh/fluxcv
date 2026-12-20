"""
Logo 上传模型（变更 resume-school-tags-company-logos）
"""

from pydantic import BaseModel


class LogoUploadResponse(BaseModel):
    url: str
