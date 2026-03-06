"""
Enhanced Matcher
模块二：增强版双匹配算法
支持关键词匹配 + 语义相似度 + 权重机制
"""

from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
from app.models import (
    UserProfile,
    Experience,
    JDAnalysisResult,
    JDComparisonResult,
    MatchSummary,
    DetailedMatch,
    Strength,
    Gap,
)


@dataclass
class MatchScore:
    """匹配得分详情"""
    keyword_score: float = 0.0
    semantic_score: float = 0.0
    relevance_score: float = 0.0
    weighted_score: float = 0.0
    matched_keywords: List[str] = None
    semantic_matches: List[str] = None
    
    def __post_init__(self):
        if self.matched_keywords is None:
            self.matched_keywords = []
        if self.semantic_matches is None:
            self.semantic_matches = []


class EnhancedMatcher:
    """增强版双匹配算法"""
    
    KEYWORD_WEIGHT = 0.40
    SEMANTIC_WEIGHT = 0.40
    RELEVANCE_WEIGHT = 0.20
    
    HARD_SKILL_BOOST = 1.5
    SOFT_SKILL_BOOST = 1.2
    KEYWORD_BOOST = 1.0
    
    @staticmethod
    def match_experiences(
        profile: UserProfile,
        jd_analysis: JDAnalysisResult,
        use_semantic: bool = True
    ) -> List[Tuple[Experience, MatchScore]]:
        """
        阶段一：经历匹配（增强版）
        从仓库中找出最相关的经历，返回带详细得分的匹配结果
        """
        jd_keywords = set(jd_analysis.keywords + jd_analysis.hard_skills + jd_analysis.soft_skills)
        keyword_weights = EnhancedMatcher._build_keyword_weights(jd_analysis)
        
        scored_experiences = []
        
        for exp in profile.experiences:
            score = EnhancedMatcher._calculate_enhanced_score(
                exp, jd_keywords, keyword_weights, jd_analysis, use_semantic
            )
            scored_experiences.append((exp, score))
        
        scored_experiences.sort(key=lambda x: x[1].weighted_score, reverse=True)
        return scored_experiences

    @staticmethod
    def _build_keyword_weights(jd_analysis: JDAnalysisResult) -> Dict[str, float]:
        """构建关键词权重字典"""
        weights = {}
        
        for skill in jd_analysis.hard_skills:
            weights[skill.lower()] = EnhancedMatcher.HARD_SKILL_BOOST
        
        for skill in jd_analysis.soft_skills:
            weights[skill.lower()] = EnhancedMatcher.SOFT_SKILL_BOOST
        
        for keyword in jd_analysis.keywords:
            if keyword.lower() not in weights:
                weights[keyword.lower()] = EnhancedMatcher.KEYWORD_BOOST
        
        return weights

    @staticmethod
    def _calculate_enhanced_score(
        exp: Experience,
        jd_keywords: set,
        keyword_weights: Dict[str, float],
        jd_analysis: JDAnalysisResult,
        use_semantic: bool
    ) -> MatchScore:
        """计算增强版匹配得分"""
        keyword_score, matched_keywords = EnhancedMatcher._calculate_keyword_score(
            exp, jd_keywords, keyword_weights
        )
        
        semantic_score, semantic_matches = 0.0, []
        if use_semantic:
            semantic_score, semantic_matches = EnhancedMatcher._calculate_semantic_score(
                exp, jd_analysis
            )
        
        relevance_score = EnhancedMatcher._calculate_relevance_score(exp, jd_analysis)
        
        weighted_score = (
            keyword_score * EnhancedMatcher.KEYWORD_WEIGHT +
            semantic_score * EnhancedMatcher.SEMANTIC_WEIGHT +
            relevance_score * EnhancedMatcher.RELEVANCE_WEIGHT
        )
        
        return MatchScore(
            keyword_score=keyword_score,
            semantic_score=semantic_score,
            relevance_score=relevance_score,
            weighted_score=weighted_score,
            matched_keywords=matched_keywords,
            semantic_matches=semantic_matches
        )

    @staticmethod
    def _calculate_keyword_score(
        exp: Experience,
        jd_keywords: set,
        keyword_weights: Dict[str, float]
    ) -> Tuple[float, List[str]]:
        """计算关键词匹配得分（带权重）"""
        score = 0.0
        matched_keywords = []
        
        exp_text = f"{exp.company} {exp.role} {exp.raw_input} {' '.join(exp.tags)}".lower()
        
        for keyword in jd_keywords:
            keyword_lower = keyword.lower()
            if keyword_lower in exp_text:
                weight = keyword_weights.get(keyword_lower, 1.0)
                score += weight
                matched_keywords.append(keyword)
        
        if exp.refined_content:
            star_text = f"{exp.refined_content.situation} {exp.refined_content.task} {exp.refined_content.action} {exp.refined_content.result}".lower()
            for keyword in jd_keywords:
                keyword_lower = keyword.lower()
                if keyword_lower in star_text and keyword not in matched_keywords:
                    weight = keyword_weights.get(keyword_lower, 1.0) * 0.5
                    score += weight
        
        max_possible = sum(keyword_weights.values()) if keyword_weights else 1
        normalized_score = min(score / max_possible * 100, 100) if max_possible > 0 else 0
        
        return normalized_score, matched_keywords

    @staticmethod
    def _calculate_semantic_score(
        exp: Experience,
        jd_analysis: JDAnalysisResult
    ) -> Tuple[float, List[str]]:
        """计算语义相似度得分（使用LLM）"""
        from app.services.llm_service import get_llm_client
        
        try:
            llm = get_llm_client()
            
            exp_text = f"{exp.company} - {exp.role}: {exp.raw_input}"
            if exp.refined_content:
                exp_text += f" {exp.refined_content.situation} {exp.refined_content.task} {exp.refined_content.action} {exp.refined_content.result}"
            
            jd_requirements = ", ".join(jd_analysis.hard_skills + jd_analysis.soft_skills + jd_analysis.keywords[:5])
            
            prompt = f"""分析以下经历与职位要求的语义匹配度。

经历描述：
{exp_text}

职位要求关键词：
{jd_requirements}

请判断这段经历与职位要求的语义相关性，返回：
1. 匹配度评分（0-100）
2. 匹配的具体能力或技能（JSON数组格式）

只返回JSON格式：{{"score": 数字, "matches": ["匹配项1", "匹配项2"]}}"""

            response = llm.generate(
                prompt=prompt,
                system_prompt="你是一个专业的简历分析专家，擅长判断经历与职位要求的匹配度。",
                temperature=0.2
            )
            
            import json
            result = json.loads(response)
            return float(result.get("score", 0)), result.get("matches", [])
            
        except Exception as e:
            print(f"[WARN] Semantic scoring failed: {e}")
            return 0.0, []

    @staticmethod
    def _calculate_relevance_score(
        exp: Experience,
        jd_analysis: JDAnalysisResult
    ) -> float:
        """计算经历相关性得分"""
        score = 50.0
        
        type_mapping = {
            "internship": ["实习", "intern", "助理"],
            "project": ["项目", "project", "开发"],
            "campus": ["社团", "学生会", "组织"],
        }
        
        exp_type = exp.type.lower() if exp.type else ""
        jd_text = " ".join(jd_analysis.keywords + jd_analysis.core_responsibilities).lower()
        
        for exp_key, keywords in type_mapping.items():
            if exp_type in [exp_key] + keywords:
                if any(kw in jd_text for kw in keywords):
                    score += 20
                    break
        
        if exp.role:
            role_lower = exp.role.lower()
            for resp in jd_analysis.core_responsibilities:
                if any(word in role_lower for word in resp.lower().split()):
                    score += 10
        
        return min(score, 100)

    @staticmethod
    def match_skills(
        profile: UserProfile,
        jd_analysis: JDAnalysisResult
    ) -> Tuple[List[str], List[str]]:
        """
        阶段二：技能匹配
        返回 (已匹配技能, 缺失技能)
        """
        user_skills = set(profile.skills)
        for exp in profile.experiences:
            user_skills.update(exp.tags)
        
        user_skills_lower = {s.lower() for s in user_skills}
        
        jd_skills = set(jd_analysis.hard_skills + jd_analysis.soft_skills)
        
        matched = [s for s in jd_skills if s.lower() in user_skills_lower]
        gaps = [s for s in jd_skills if s.lower() not in user_skills_lower]
        
        return matched, gaps

    @staticmethod
    def get_match_explanation(exp: Experience, score: MatchScore) -> str:
        """生成匹配解释"""
        explanations = []
        
        if score.matched_keywords:
            explanations.append(f"关键词匹配: {', '.join(score.matched_keywords[:5])}")
        
        if score.semantic_matches:
            explanations.append(f"语义关联: {', '.join(score.semantic_matches[:3])}")
        
        if score.keyword_score > 50:
            explanations.append("经历描述与JD高度相关")
        elif score.keyword_score > 30:
            explanations.append("经历描述与JD有一定相关性")
        
        return " | ".join(explanations) if explanations else "基础匹配"

    @staticmethod
    def comprehensive_compare(
        profile: UserProfile,
        jd_text: str,
        jd_analysis: JDAnalysisResult
    ) -> JDComparisonResult:
        """
        完整对比（使用 LLM）
        """
        from app.routes.jd import llm_compare_jd
        import asyncio
        
        print("[INFO] Performing comprehensive comparison with enhanced matching...")
        
        try:
            return asyncio.run(llm_compare_jd(profile, jd_text, jd_analysis))
        except Exception as e:
            print(f"[WARN] LLM comparison failed: {e}, using fallback")
            return JDComparisonResult(
                match_summary=MatchSummary(overall_score=50, match_level="average"),
                detailed_matches=[],
                strengths=[],
                gaps=[Gap(gap="LLM分析失败", importance="critical", reason=str(e))],
                optimization_priorities=[],
            )
