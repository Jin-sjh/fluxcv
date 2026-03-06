"""
Common Models
通用数据模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from typing import Literal


class ChatMessage(BaseModel):
    """Chat message"""
    role: Literal["user", "assistant", "system"]
    content: str


class ChatRequest(BaseModel):
    """Chat request"""
    messages: List[ChatMessage]
    job_type: Optional[str] = None
    user_id: Optional[str] = None
    stream: bool = False


class ChatResponse(BaseModel):
    """Chat response"""
    message: ChatMessage
    star_extracted: Optional[dict] = None
    should_extract: bool = False


class GapFillRequest(BaseModel):
    """Gap fill request"""
    user_id: str
    gap_skill: str
    user_input: str


class GapFillResponse(BaseModel):
    """Gap fill response"""
    success: bool
    message: str
    extracted_experience: Optional[dict] = None


class ModelConfigRequest(BaseModel):
    """Model configuration request"""
    api_key: str = Field(..., description="API密钥")
    base_url: str = Field(..., description="API端点URL")
    default_model: str = Field(..., description="默认模型")
    instructor_model: Optional[str] = Field(default=None, description="结构化输出模型")


class ModelConfigResponse(BaseModel):
    """Model configuration response"""
    success: bool
    message: str
    config: Optional[dict] = None


class TestConnectionRequest(BaseModel):
    """Test connection request"""
    api_key: Optional[str] = None
    base_url: str
    model: str


class OptimizationRequest(BaseModel):
    """Experience optimization request"""
    original_text: str
    context: str
    target_keywords: List[str]


class OptimizationResponse(BaseModel):
    """Experience optimization response"""
    improved_version: str
    reason: str
    added_keywords: List[str]
