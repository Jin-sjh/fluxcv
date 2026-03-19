"""
Optimization Models
简历优化相关模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum


class TaskCategory(str, Enum):
    """优化任务类别"""
    EXPERIENCE = "experience"
    SKILLS = "skills"
    EDUCATION = "education"
    FORMAT = "format"
    KEYWORDS = "keywords"
    QUANTIFICATION = "quantification"
    STAR_METHOD = "star_method"
    JD_ALIGNMENT = "jd_alignment"


class TaskPriority(str, Enum):
    """任务优先级"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class FollowUpQuestion(BaseModel):
    """追问问题"""
    question: str = Field(..., description="追问问题")
    purpose: str = Field(..., description="追问目的")
    hint: str = Field(..., description="回答提示")


class EvaluationSummary(BaseModel):
    """简历评价摘要"""
    content_completeness: dict = Field(default_factory=dict, description="内容完整性评分")
    jd_match: dict = Field(default_factory=dict, description="JD匹配度评分")
    quantification: dict = Field(default_factory=dict, description="成果量化评分")
    expression_quality: dict = Field(default_factory=dict, description="表达质量评分")
    differentiation: dict = Field(default_factory=dict, description="差异化亮点评分")


class JDCustomizationGap(BaseModel):
    """JD定制化差距"""
    jd_requirement: str = Field(..., description="JD具体要求")
    current_status: str = Field(..., description="当前简历状态")
    gap_level: str = Field(..., description="差距级别")
    task_id: str = Field(..., description="对应的任务ID")


class OptimizationTask(BaseModel):
    """结构化的单条优化任务"""
    id: str = Field(..., description="任务唯一标识")
    category: str = Field(..., description="任务类别")
    priority: str = Field(..., description="优先级")
    issue: str = Field(..., description="问题描述")
    suggestion: str = Field(..., description="具体优化建议")
    target_section: Optional[str] = Field(None, description="目标简历部分")
    jd_reference: Optional[str] = Field(None, description="对应的JD要求")
    keywords: List[str] = Field(default_factory=list, description="相关关键词")
    example: Optional[str] = Field(None, description="示例内容")
    follow_up_questions: List[FollowUpQuestion] = Field(default_factory=list, description="追问问题列表")
    status: str = Field(default="pending", description="任务状态")
    user_input: Optional[str] = Field(None, description="用户输入")
    ai_response: Optional[str] = Field(None, description="AI响应")
    completed_at: Optional[str] = Field(None, description="完成时间")


class ComprehensiveAnalysisResult(BaseModel):
    """全面分析结果"""
    evaluation_summary: EvaluationSummary = Field(..., description="评价摘要")
    tasks: List[OptimizationTask] = Field(default_factory=list, description="优化任务列表")
    jd_customization_gaps: List[JDCustomizationGap] = Field(default_factory=list, description="JD定制化差距")


class StarContent(BaseModel):
    """STAR结构化内容"""
    situation: str = Field(default="", description="背景/情境")
    task: str = Field(default="", description="任务/目标")
    action: str = Field(default="", description="行动/措施")
    result: str = Field(default="", description="结果/成果")
    optimized_text: str = Field(default="", description="优化后的完整描述")


class OptimizedContent(BaseModel):
    """优化后的内容"""
    task_id: str = Field(..., description="关联的优化任务ID")
    target_section: str = Field(..., description="目标部分")
    user_input: str = Field(default="", description="用户原始输入")
    optimized_text: str = Field(default="", description="AI优化后的文本")
    star_content: Optional[StarContent] = Field(None, description="STAR结构化内容")
    status: str = Field(default="pending", description="状态：pending/confirmed/skipped")


class ChatMessage(BaseModel):
    """聊天消息"""
    role: str = Field(..., description="角色：user/assistant")
    content: str = Field(..., description="消息内容")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ChatSession(BaseModel):
    """聊天会话"""
    session_id: str = Field(..., description="会话ID")
    user_id: str = Field(..., description="用户ID")
    task_id: str = Field(..., description="当前处理的任务ID")
    messages: List[ChatMessage] = Field(default_factory=list, description="聊天历史")
    collected_info: dict = Field(default_factory=dict, description="收集到的信息")
    star_content: Optional[StarContent] = Field(None, description="生成的STAR内容")
    is_complete: bool = Field(default=False, description="是否完成")
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class OptimizationSession(BaseModel):
    """优化会话"""
    session_id: str = Field(..., description="会话唯一标识")
    user_id: str = Field(..., description="用户ID")
    jd_text: str = Field(default="", description="JD文本")
    tasks: List[OptimizationTask] = Field(default_factory=list, description="优化任务列表")
    optimized_contents: List[OptimizedContent] = Field(default_factory=list, description="优化后的内容列表")
    chat_sessions: Dict[str, ChatSession] = Field(default_factory=dict, description="聊天会话字典")
    completed_tasks: List[str] = Field(default_factory=list, description="已完成的任务ID")
    skipped_tasks: List[str] = Field(default_factory=list, description="已跳过的任务ID")
    evaluation_summary: Optional[EvaluationSummary] = Field(None, description="评价摘要")
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class OptimizationStartRequest(BaseModel):
    """开始优化请求"""
    user_id: str
    jd_text: str
    current_resume: Optional[dict] = None


class OptimizationStartResponse(BaseModel):
    """开始优化响应"""
    success: bool
    session_id: str
    evaluation_summary: Optional[EvaluationSummary] = None
    tasks: List[OptimizationTask] = Field(default_factory=list)
    jd_customization_gaps: List[JDCustomizationGap] = Field(default_factory=list)
    message: str


class ChatRequest(BaseModel):
    """聊天请求"""
    session_id: str
    task_id: str
    user_message: str


class ChatResponse(BaseModel):
    """聊天响应"""
    success: bool
    response_type: str = Field(..., description="question/clarification/star_result")
    message: str
    collected_info: dict = Field(default_factory=dict)
    star_content: Optional[StarContent] = None
    is_complete: bool = False


class GenerateResumeRequest(BaseModel):
    """生成优化简历请求"""
    session_id: str


class GenerateResumeResponse(BaseModel):
    """生成优化简历响应"""
    success: bool
    optimized_resume: Optional[dict] = None
    optimization_summary: Optional[dict] = None
    message: str


OptimizationSuggestion = OptimizationTask
