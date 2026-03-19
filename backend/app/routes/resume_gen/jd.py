"""
JD API Routes (Module 2)
模块二：JD 解析 API
"""

from fastapi import APIRouter, HTTPException

from app.models import (
    JDAnalysisRequest,
    JDAnalysisResult,
    JDAnalysisResponse,
    SkillMatchDetail,
    SkillExtractionResult,
    ExtractedSkill,
)
from app.modules.resume_gen import JDParser
from app.modules.data_entry import ProfileService
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=JDAnalysisResponse)
async def analyze_jd(request: JDAnalysisRequest):
    """分析 JD 并返回匹配分析结果"""
    try:
        # 1. 解析 JD
        analysis = await JDParser.parse_async(request.jd_text)
        
        # 2. 获取用户档案
        profile = await ProfileService.get_profile(request.user_id)
        
        # 3. 计算技能匹配
        user_skills = set(profile.skills) if profile else set()
        if profile:
            for exp in profile.experiences:
                user_skills.update(exp.tags)
        
        user_skills_lower = {s.lower() for s in user_skills}
        jd_skills = set(analysis.hard_skills + analysis.soft_skills)
        
        matched_skills = [s for s in jd_skills if s.lower() in user_skills_lower]
        gaps = [s for s in jd_skills if s.lower() not in user_skills_lower]
        
        # 4. 计算匹配分数
        keyword_score = 0
        semantic_score = 0
        match_details = []
        
        if jd_skills:
            keyword_score = int(len(matched_skills) / len(jd_skills) * 100)
            
            # 构建匹配详情
            for skill in jd_skills:
                skill_lower = skill.lower()
                matched = skill_lower in user_skills_lower
                # 查找最佳匹配
                best_match = None
                for user_skill in user_skills:
                    if user_skill.lower() == skill_lower:
                        best_match = user_skill
                        break
                
                match_details.append(SkillMatchDetail(
                    keyword=skill,
                    similarity=100.0 if matched else 0.0,
                    matched=matched,
                    match_type="exact" if matched else "none",
                    best_match=best_match
                ))
        
        # 计算综合分数（关键词匹配占70%，语义匹配占30%）
        score = int(keyword_score * 0.7 + semantic_score * 0.3)
        if score == 0 and matched_skills:
            # 如果有匹配技能但分数为0，给一个基础分
            score = max(30, int(len(matched_skills) / max(len(jd_skills), 1) * 60))
        
        # 5. 提取用户技能（用于展示）
        extracted_skills = SkillExtractionResult(
            extracted_skills=[
                ExtractedSkill(skill=s, source="profile", proficiency="familiar", evidence="")
                for s in user_skills
            ],
            skill_categories={}
        )
        
        # 6. 构建响应
        response = JDAnalysisResponse(
            analysis=analysis,
            matched_skills=matched_skills,
            gaps=gaps,
            score=score,
            keyword_score=keyword_score,
            semantic_score=semantic_score,
            match_details=match_details,
            detailed_tasks=[],
            llm_match_result=None,
            extracted_skills=extracted_skills
        )
        
        return response
        
    except Exception as e:
        logger.error(f"JD analysis failed: {e}")
        # 返回一个默认的响应，避免前端崩溃
        return JDAnalysisResponse(
            analysis=JDAnalysisResult(
                keywords=[],
                hard_skills=[],
                soft_skills=[],
                core_responsibilities=[]
            ),
            matched_skills=[],
            gaps=[],
            score=0,
            keyword_score=0,
            semantic_score=0,
            match_details=[],
            detailed_tasks=[],
            llm_match_result=None,
            extracted_skills=None
        )
