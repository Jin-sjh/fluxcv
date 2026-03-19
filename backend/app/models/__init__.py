"""
fluxCV Data Models
统一数据模型定义
"""

from .base import (
    StarExperience,
    BasicInfo,
    Education,
    Experience,
    UserProfile,
)
from .jd import (
    JDAnalysisRequest,
    JDAnalysisResult,
    JDAnalysisResponse,
    SkillMatchDetail,
    ExtractedSkill,
    SkillExtractionResult,
    MatchSummary,
    DetailedMatch,
    Strength,
    Gap,
    OptimizationPriority,
    JDComparisonResult,
)
from .resume import (
    ResumeExperience,
    ResumeBasicInfo,
    ResumeContent,
    ResumeGenerateRequest,
    ResumeGenerateResponse,
)
from .common import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    GapFillRequest,
    GapFillResponse,
    OptimizationRequest,
    OptimizationResponse,
    ModelConfigRequest,
    ModelConfigResponse,
    TestConnectionRequest,
)
from .optimization import (
    FollowUpQuestion,
    EvaluationSummary,
    JDCustomizationGap,
    OptimizationSuggestion,
    OptimizationTask,
    ComprehensiveAnalysisResult,
    StarContent,
    OptimizedContent,
    ChatSession,
    OptimizationSession,
    OptimizationStartRequest,
    OptimizationStartResponse,
    GenerateResumeRequest,
    GenerateResumeResponse,
)

__all__ = [
    # Base models
    "StarExperience",
    "BasicInfo",
    "Education",
    "Experience",
    "UserProfile",
    # JD models
    "JDAnalysisRequest",
    "JDAnalysisResult",
    "JDAnalysisResponse",
    "SkillMatchDetail",
    "ExtractedSkill",
    "SkillExtractionResult",
    "MatchSummary",
    "DetailedMatch",
    "Strength",
    "Gap",
    "OptimizationPriority",
    "JDComparisonResult",
    # Resume models
    "ResumeExperience",
    "ResumeBasicInfo",
    "ResumeContent",
    "ResumeGenerateRequest",
    "ResumeGenerateResponse",
    # Common models
    "ChatMessage",
    "ChatRequest",
    "ChatResponse",
    "GapFillRequest",
    "GapFillResponse",
    "OptimizationRequest",
    "OptimizationResponse",
    "ModelConfigRequest",
    "ModelConfigResponse",
    "TestConnectionRequest",
    # Optimization models
    "FollowUpQuestion",
    "EvaluationSummary",
    "JDCustomizationGap",
    "OptimizationSuggestion",
    "OptimizationTask",
    "ComprehensiveAnalysisResult",
    "StarContent",
    "OptimizedContent",
    "ChatSession",
    "OptimizationSession",
    "OptimizationStartRequest",
    "OptimizationStartResponse",
    "GenerateResumeRequest",
    "GenerateResumeResponse",
]
