"""
Resume Import models and constants.
"""

from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.models.base import ScenarioKey

# --- constants (design D7) -------------------------------------------------

IMPORT_FILE_MAX_BYTES = 5 * 1024 * 1024
IMPORT_EXTRACT_MAX_CHARS = 30000
IMPORT_PROJECTS_MAX = 20
IMPORT_POINTS_PER_PROJECT_MAX = 20
IMPORT_LINE_MAX_CHARS = 2000
IMPORT_TAGS_MAX = 5
IMPORT_TAG_MAX_CHARS = 20
IMPORT_METRIC_MAX_CHARS = 100
IMPORT_TITLE_MAX_CHARS = 100
IMPORT_SOURCE_MAX_CHARS = 100000

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx"}
DOCX_MAX_ENTRIES = 2000
DOCX_MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024


# --- response models (task 1.1) -------------------------------------------


class ImportTextExtraction(BaseModel):
    """Response for POST /api/import/{user_id}/extract"""

    text: str = Field(..., description="提取出的纯文本")
    filename: str = Field(..., description="文件名（仅 basename）")


# --- request models (task 1.2) ----------------------------------------------


class ImportSourceRequest(BaseModel):
    """Request for POST /api/import/{user_id}/source"""

    model_config = {"extra": "forbid"}

    text: str = Field(..., min_length=1, max_length=IMPORT_SOURCE_MAX_CHARS, description="简历原文")
    title: Optional[str] = Field(None, max_length=IMPORT_TITLE_MAX_CHARS, description="快照标题")
    scenario: Optional[ScenarioKey] = Field(None, description="场景")

    @field_validator("text")
    @classmethod
    def _text_not_whitespace(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("简历内容不能为空")
        return v
