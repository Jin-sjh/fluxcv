"""
JD Analysis API Routes
Handles job description analysis and matching
"""

from fastapi import APIRouter, HTTPException
from typing import List
import json

from app.models import (
    JDAnalysisRequest,
    JDAnalysisResult,
    JDAnalysisResponse,
    JDComparisonResult,
    SkillExtractionResult,
    ExtractedSkill,
    MatchSummary,
    DetailedMatch,
    Strength,
    Gap,
    OptimizationPriority,
    SkillMatchDetail,
    OptimizationSuggestion,
    UserProfile,
)
from app.services import get_async_openai_client, create_instructor_response_async
from app.services.llm_service import extract_json_from_content
from app.utils import get_logger
from app.config import settings

logger = get_logger(__name__)
router = APIRouter()

JD_ANALYSIS_PROMPT = """分析以下职位描述(JD)，提取关键信息：

1. **硬技能：** 工具、技术、语言等具体技能要求
2. **软素质：** 沟通能力、执行力、抗压能力等
3. **高频关键词：** JD中出现3次以上的业务词汇
4. **核心职责：** 该岗位的主要工作内容

请以JSON格式输出：
{
  "keywords": ["关键词1", "关键词2"],
  "hard_skills": ["硬技能1", "硬技能2"],
  "soft_skills": ["软素质1", "软素质2"],
  "core_responsibilities": ["职责1", "职责2"]
}"""

LLM_SKILL_EXTRACTION_PROMPT = """你是一位专业的简历分析师。请从用户的简历信息中提取所有相关的技能和能力。

**提取范围：**
1. 明确声明的技能（如技能列表）
2. 从经历描述中推断的技能
3. 项目经验中体现的能力
4. 荣誉奖项反映的能力

**输出格式（JSON）：**
{
  "extracted_skills": [
    {
      "skill": "技能名称",
      "source": "来源（skills/experience/project/honor）",
      "proficiency": "熟练程度（expert/proficient/familiar）",
      "evidence": "支撑证据（简短描述）"
    }
  ],
  "skill_categories": {
    "technical": ["技术技能1", "技术技能2"],
    "soft": ["软技能1", "软技能2"],
    "domain": ["领域知识1", "领域知识2"],
    "tools": ["工具1", "工具2"]
  }
}"""

LLM_JD_COMPARISON_PROMPT = """你是一位资深的招聘专家和简历顾问。请全面分析用户简历与目标职位的匹配情况。

**分析维度：**
1. **技能匹配**：硬技能、软技能、工具技能
2. **经验匹配**：工作年限、行业经验、项目类型
3. **能力匹配**：核心能力、专业能力、通用能力
4. **潜力评估**：学习能力、成长空间、可迁移能力

**输出格式（JSON）：**
{
  "match_summary": {
    "overall_score": 0-100,
    "skill_match_score": 0-100,
    "experience_match_score": 0-100,
    "potential_score": 0-100,
    "match_level": "excellent/good/average/weak"
  },
  "detailed_matches": [
    {
      "category": "skills/experience/ability/potential",
      "jd_requirement": "JD要求",
      "user_evidence": "用户简历中的证据",
      "match_score": 0-100,
      "match_type": "exact/synonym/related/transferable/none",
      "notes": "备注说明"
    }
  ],
  "strengths": [
    {
      "point": "优势点",
      "evidence": "简历证据",
      "relevance": "与JD的关联度"
    }
  ],
  "gaps": [
    {
      "gap": "差距点",
      "importance": "critical/important/minor",
      "reason": "差距原因",
      "suggestion": "弥补建议",
      "effort": "弥补难度（high/medium/low）"
    }
  ],
  "optimization_priorities": [
    {
      "priority": 1,
      "action": "优化行动",
      "target_section": "简历部分",
      "expected_improvement": "预期提升"
    }
  ]
}"""


async def get_profile(user_id: str) -> UserProfile:
    """Get user profile - will be imported from profile routes"""
    from app.routes.profile import get_profile as _get_profile
    return await _get_profile(user_id)


async def llm_extract_skills(user_profile: UserProfile) -> SkillExtractionResult:
    """Extract skills from user profile using LLM"""
    try:
        resume_info = {
            "basic_info": user_profile.basic_info.model_dump() if user_profile.basic_info else {},
            "experiences": [
                {
                    "company": exp.company,
                    "role": exp.role,
                    "description": exp.description or exp.raw_input,
                    "tags": exp.tags
                }
                for exp in user_profile.experiences
            ],
            "skills": user_profile.skills,
            "honors": user_profile.honors,
            "education": [edu.model_dump() for edu in user_profile.education] if user_profile.education else []
        }
        
        client = get_async_openai_client()
        response = await client.chat.completions.create(
            model=settings.INSTRUCTOR_MODEL,
            messages=[
                {"role": "system", "content": LLM_SKILL_EXTRACTION_PROMPT},
                {"role": "user", "content": f"请从以下简历信息中提取技能，以JSON格式输出：\n\n{json.dumps(resume_info, ensure_ascii=False, indent=2)}"}
            ],
            temperature=0.2,
        )
        
        raw_content = response.choices[0].message.content
        if not raw_content:
            raise ValueError("Empty response from LLM")
        
        extracted_content = extract_json_from_content(raw_content)
        result = json.loads(extracted_content)
        
        extracted_skills = [
            ExtractedSkill(
                skill=s.get("skill", ""),
                source=s.get("source", ""),
                proficiency=s.get("proficiency", "familiar"),
                evidence=s.get("evidence", "")
            )
            for s in result.get("extracted_skills", [])
        ]
        
        return SkillExtractionResult(
            extracted_skills=extracted_skills,
            skill_categories=result.get("skill_categories", {})
        )
    
    except Exception as e:
        logger.warning(f"LLM skill extraction failed: {e}")
        return SkillExtractionResult(
            extracted_skills=[
                ExtractedSkill(skill=s, source="skills", proficiency="familiar", evidence="")
                for s in user_profile.skills
            ],
            skill_categories={"technical": user_profile.skills}
        )


async def llm_compare_jd(
    user_profile: UserProfile,
    jd_text: str,
    jd_analysis: JDAnalysisResult
) -> JDComparisonResult:
    """Comprehensive JD comparison using LLM"""
    try:
        comparison_context = {
            "user_profile": {
                "name": user_profile.basic_info.name if user_profile.basic_info else "",
                "experiences": [
                    {
                        "company": exp.company,
                        "role": exp.role,
                        "description": exp.description or exp.raw_input or "",
                        "tags": exp.tags or []
                    }
                    for exp in user_profile.experiences
                ] if user_profile.experiences else [],
                "skills": user_profile.skills or [],
                "honors": user_profile.honors or [],
                "education": [edu.model_dump() for edu in user_profile.education] if user_profile.education else []
            },
            "jd_analysis": {
                "keywords": jd_analysis.keywords or [],
                "hard_skills": jd_analysis.hard_skills or [],
                "soft_skills": jd_analysis.soft_skills or [],
                "core_responsibilities": jd_analysis.core_responsibilities or []
            },
            "jd_full_text": jd_text[:1500] if jd_text else ""
        }
        
        logger.debug(f"LLM JD Comparison - User experiences: {len(comparison_context['user_profile']['experiences'])}")
        
        client = get_async_openai_client()
        response = await client.chat.completions.create(
            model=settings.INSTRUCTOR_MODEL,
            messages=[
                {"role": "system", "content": LLM_JD_COMPARISON_PROMPT},
                {"role": "user", "content": f"请分析以下简历与JD的匹配情况，以JSON格式输出：\n\n{json.dumps(comparison_context, ensure_ascii=False, indent=2)}"}
            ],
            temperature=0.3,
            max_tokens=4096
        )
        
        raw_content = response.choices[0].message.content
        if not raw_content:
            raise ValueError("Empty response from LLM")
        
        extracted_content = extract_json_from_content(raw_content)
        result = json.loads(extracted_content)
        
        summary = result.get("match_summary", {})
        match_summary = MatchSummary(
            overall_score=summary.get("overall_score", 0),
            skill_match_score=summary.get("skill_match_score", 0),
            experience_match_score=summary.get("experience_match_score", 0),
            potential_score=summary.get("potential_score", 0),
            match_level=summary.get("match_level", "average")
        )
        
        detailed_matches = [
            DetailedMatch(
                category=m.get("category", ""),
                jd_requirement=m.get("jd_requirement", ""),
                user_evidence=m.get("user_evidence", ""),
                match_score=m.get("match_score", 0),
                match_type=m.get("match_type", "none"),
                notes=m.get("notes", "")
            )
            for m in result.get("detailed_matches", [])
        ]
        
        strengths = [
            Strength(
                point=s.get("point", ""),
                evidence=s.get("evidence", ""),
                relevance=s.get("relevance", "")
            )
            for s in result.get("strengths", [])
        ]
        
        gaps = [
            Gap(
                gap=g.get("gap", ""),
                importance=g.get("importance", "minor"),
                reason=g.get("reason", ""),
                suggestion=g.get("suggestion", ""),
                effort=g.get("effort", "medium")
            )
            for g in result.get("gaps", [])
        ]
        
        optimization_priorities = [
            OptimizationPriority(
                priority=o.get("priority", 1),
                action=o.get("action", ""),
                target_section=o.get("target_section", ""),
                expected_improvement=o.get("expected_improvement", "")
            )
            for o in result.get("optimization_priorities", [])
        ]
        
        return JDComparisonResult(
            match_summary=match_summary,
            detailed_matches=detailed_matches,
            strengths=strengths,
            gaps=gaps,
            optimization_priorities=optimization_priorities
        )
    
    except Exception as e:
        logger.error(f"LLM JD comparison failed: {e}")
        return JDComparisonResult(
            match_summary=MatchSummary(overall_score=0, match_level="unknown"),
            detailed_matches=[],
            strengths=[],
            gaps=[Gap(gap="分析失败", importance="critical", reason=str(e))],
            optimization_priorities=[]
        )


def generate_default_suggestions(
    gaps: List[str],
    user_profile: UserProfile,
    analysis: JDAnalysisResult
) -> List[OptimizationSuggestion]:
    """Generate default optimization suggestions (fallback)"""
    suggestions = []
    
    for i, gap in enumerate(gaps[:3]):
        suggestions.append(OptimizationSuggestion(
            id=f"sugg_skill_{i+1}",
            category="skills",
            priority="high",
            issue=f"简历中缺少 '{gap}' 相关技能",
            suggestion=f"补充 '{gap}' 相关的经历或项目，突出你在这方面的能力",
            target_section="技能列表",
            keywords=[gap]
        ))
    
    for i, exp in enumerate(user_profile.experiences[:2]):
        if not exp.description or len(exp.description) < 50:
            suggestions.append(OptimizationSuggestion(
                id=f"sugg_exp_{i+1}",
                category="experience",
                priority="high",
                issue=f"{exp.company} - {exp.role} 经历描述较简单",
                suggestion="使用STAR法则（情境-任务-行动-结果）描述经历，补充量化数据和具体成果",
                target_section=f"{exp.company} - {exp.role}",
                keywords=["STAR法则", "量化成果"]
            ))
    
    if analysis.keywords:
        suggestions.append(OptimizationSuggestion(
            id="sugg_keywords",
            category="keywords",
            priority="medium",
            issue="简历中JD关键词体现不足",
            suggestion="在简历经历中自然融入以下关键词",
            target_section="整体简历",
            keywords=analysis.keywords[:5]
        ))
    
    return suggestions


@router.post("/jd/analyze", response_model=JDAnalysisResponse)
async def analyze_jd(request: JDAnalysisRequest):
    """
    Analyze JD and compare with user profile using LLM-based matching
    """
    try:
        logger.info(f"Starting JD analysis for user: {request.user_id}")
        logger.debug(f"JD text length: {len(request.jd_text)}")
        
        analysis = await create_instructor_response_async(
            response_model=JDAnalysisResult,
            messages=[
                {"role": "system", "content": JD_ANALYSIS_PROMPT},
                {"role": "user", "content": f"请分析以下职位描述：\n\n{request.jd_text}"}
            ],
            temperature=0.2,
        )
        
        logger.info(f"JD analysis completed. Keywords: {len(analysis.keywords)}, Hard skills: {len(analysis.hard_skills)}")
        
        user_profile = await get_profile(request.user_id)
        logger.info(f"User profile loaded. Experiences: {len(user_profile.experiences)}, Skills: {len(user_profile.skills)}")
        
        extracted_skills_result = await llm_extract_skills(user_profile)
        user_skills = [s.skill for s in extracted_skills_result.extracted_skills]
        
        basic_skills = list(set(user_profile.skills + [
            tag for exp in user_profile.experiences for tag in exp.tags
        ]))
        user_skills = list(set(user_skills + basic_skills))
        
        all_jd_skills = analysis.hard_skills + analysis.soft_skills + analysis.keywords
        
        logger.debug(f"JD skills count: {len(all_jd_skills)}")
        logger.debug(f"User skills count: {len(user_skills)}")
        
        llm_comparison_result = await llm_compare_jd(user_profile, request.jd_text, analysis)
        
        logger.debug(f"LLM score: {llm_comparison_result.match_summary.overall_score}")
        
        final_score = llm_comparison_result.match_summary.overall_score
        
        matched_skills = [
            dm.jd_requirement
            for dm in llm_comparison_result.detailed_matches
            if dm.match_score >= 50
        ]
        
        gaps = [
            g.gap
            for g in llm_comparison_result.gaps
            if g.importance in ["critical", "important"]
        ]
        if not gaps:
            gaps = [g.gap for g in llm_comparison_result.gaps]
        
        detailed_suggestions = []
        try:
            if llm_comparison_result.optimization_priorities:
                for i, priority in enumerate(llm_comparison_result.optimization_priorities):
                    matching_gap = next(
                        (g for g in llm_comparison_result.gaps if g.suggestion == priority.action),
                        None
                    )
                    detailed_suggestions.append(OptimizationSuggestion(
                        id=f"llm_sugg_{i+1}",
                        category="experience" if "经历" in priority.target_section else "skills",
                        priority="high" if priority.priority <= 2 else "medium",
                        issue=matching_gap.gap if matching_gap else priority.action,
                        suggestion=priority.action,
                        target_section=priority.target_section,
                        keywords=[],
                        example=priority.expected_improvement
                    ))
            
            if len(detailed_suggestions) < 3:
                detailed_suggestions.extend(
                    generate_default_suggestions(gaps, user_profile, analysis)
                )
                
        except Exception as e:
            logger.warning(f"Failed to generate detailed suggestions: {e}")
            detailed_suggestions = generate_default_suggestions(gaps, user_profile, analysis)
        
        match_details = [
            SkillMatchDetail(
                keyword=dm.jd_requirement,
                similarity=dm.match_score / 100.0,
                matched=dm.match_score >= 50,
                match_type=dm.match_type,
                best_match=dm.user_evidence
            )
            for dm in llm_comparison_result.detailed_matches
        ]
        
        logger.info(f"JD analysis completed successfully. Final score: {final_score}")
        
        return JDAnalysisResponse(
            analysis=analysis,
            matched_skills=list(set(matched_skills)),
            gaps=gaps,
            score=final_score,
            keyword_score=llm_comparison_result.match_summary.skill_match_score,
            semantic_score=llm_comparison_result.match_summary.experience_match_score,
            match_details=match_details,
            detailed_suggestions=detailed_suggestions,
            llm_match_result=llm_comparison_result,
            extracted_skills=extracted_skills_result
        )
    
    except Exception as e:
        logger.error(f"JD analysis error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"职位分析失败: {str(e)}")
