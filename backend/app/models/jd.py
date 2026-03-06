"""
JD Analysis & Matching Models
模块二：JD匹配与简历生成核心模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from app.models.optimization import OptimizationSuggestion


class JDAnalysisRequest(BaseModel):
    """JD analysis request"""
    jd_text: str
    user_id: str


class JDAnalysisResult(BaseModel):
    """JD analysis result"""
    keywords: List[str] = Field(..., description="提取的关键词")
    hard_skills: List[str] = Field(..., description="硬技能要求")
    soft_skills: List[str] = Field(..., description="软素质要求")
    core_responsibilities: List[str] = Field(..., description="核心职责")


class SkillMatchDetail(BaseModel):
    """Single skill match detail"""
    keyword: str = Field(..., description="JD关键词")
    similarity: float = Field(default=0, description="语义相似度")
    matched: bool = Field(..., description="是否匹配")
    match_type: Optional[str] = Field(default=None, description="匹配类型: exact/partial/synonym/related/semantic/none")
    best_match: Optional[str] = Field(default=None, description="最佳匹配的用户技能")


class ExtractedSkill(BaseModel):
    """从简历中提取的技能"""
    skill: str = Field(..., description="技能名称")
    source: str = Field(default="", description="来源")
    proficiency: str = Field(default="familiar", description="熟练程度")
    evidence: str = Field(default="", description="支撑证据")


class SkillExtractionResult(BaseModel):
    """技能提取结果"""
    extracted_skills: List[ExtractedSkill] = Field(default_factory=list)
    skill_categories: Dict[str, List[str]] = Field(default_factory=dict)


class MatchSummary(BaseModel):
    """匹配摘要"""
    overall_score: int = Field(default=0, ge=0, le=100)
    skill_match_score: int = Field(default=0, ge=0, le=100)
    experience_match_score: int = Field(default=0, ge=0, le=100)
    potential_score: int = Field(default=0, ge=0, le=100)
    match_level: str = Field(default="average")


class DetailedMatch(BaseModel):
    """详细匹配项"""
    category: str = Field(default="")
    jd_requirement: str = Field(default="")
    user_evidence: str = Field(default="")
    match_score: int = Field(default=0)
    match_type: str = Field(default="none")
    notes: str = Field(default="")


class Strength(BaseModel):
    """优势项"""
    point: str = Field(default="")
    evidence: str = Field(default="")
    relevance: str = Field(default="")


class Gap(BaseModel):
    """差距项"""
    gap: str = Field(default="")
    importance: str = Field(default="minor")
    reason: str = Field(default="")
    suggestion: str = Field(default="")
    effort: str = Field(default="medium")


class OptimizationPriority(BaseModel):
    """优化优先级"""
    priority: int = Field(default=1)
    action: str = Field(default="")
    target_section: str = Field(default="")
    expected_improvement: str = Field(default="")


class JDComparisonResult(BaseModel):
    """JD对比结果"""
    match_summary: MatchSummary = Field(default_factory=MatchSummary)
    detailed_matches: List[DetailedMatch] = Field(default_factory=list)
    strengths: List[Strength] = Field(default_factory=list)
    gaps: List[Gap] = Field(default_factory=list)
    optimization_priorities: List[OptimizationPriority] = Field(default_factory=list)


class JDAnalysisResponse(BaseModel):
    """JD analysis response with matching"""
    analysis: JDAnalysisResult
    matched_skills: List[str] = Field(..., description="已匹配的技能")
    gaps: List[str] = Field(..., description="能力缺口")
    score: int = Field(..., ge=0, le=100, description="综合匹配度分数")
    keyword_score: int = Field(default=0, ge=0, le=100, description="关键词匹配分数")
    semantic_score: int = Field(default=0, ge=0, le=100, description="语义匹配分数")
    match_details: List[SkillMatchDetail] = Field(default=[], description="详细匹配信息")
    detailed_suggestions: List[OptimizationSuggestion] = Field(default_factory=list, description="详细优化建议")
    llm_match_result: Optional[JDComparisonResult] = Field(default=None, description="大模型匹配结果")
    extracted_skills: Optional[SkillExtractionResult] = Field(default=None, description="提取的技能")
