"""
Matcher
模块二：双匹配算法
负责经历匹配和技能匹配（支持增强模式）
"""

from typing import List, Tuple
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


class Matcher:
    """双匹配算法"""

    @staticmethod
    def match_experiences(
        profile: UserProfile,
        jd_analysis: JDAnalysisResult,
        use_enhanced: bool = True
    ) -> List[Tuple[Experience, float]]:
        """
        阶段一：经历匹配
        从仓库中找出最相关的经历
        """
        if use_enhanced:
            try:
                from app.modules.resume_gen.enhanced_matcher import EnhancedMatcher
                enhanced_results = EnhancedMatcher.match_experiences(profile, jd_analysis, use_semantic=True)
                return [(exp, score.weighted_score) for exp, score in enhanced_results]
            except Exception as e:
                print(f"[WARN] Enhanced matching failed, falling back to basic: {e}")
        
        jd_keywords = set(jd_analysis.keywords + jd_analysis.hard_skills + jd_analysis.soft_skills)
        scored_experiences = []
        
        for exp in profile.experiences:
            score = Matcher._calculate_experience_score(exp, jd_keywords)
            scored_experiences.append((exp, score))
        
        scored_experiences.sort(key=lambda x: x[1], reverse=True)
        return scored_experiences

    @staticmethod
    def _calculate_experience_score(exp: Experience, jd_keywords: set) -> float:
        """计算单个经历的匹配分数"""
        score = 0.0
        exp_text = f"{exp.company} {exp.role} {exp.raw_input} {' '.join(exp.tags)}"
        
        for keyword in jd_keywords:
            if keyword.lower() in exp_text.lower():
                score += 1.0
        
        if exp.refined_content:
            star_text = f"{exp.refined_content.situation} {exp.refined_content.task} {exp.refined_content.action} {exp.refined_content.result}"
            for keyword in jd_keywords:
                if keyword.lower() in star_text.lower():
                    score += 0.5
        
        return score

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
        
        jd_skills = set(jd_analysis.hard_skills + jd_analysis.soft_skills)
        
        matched = [s for s in jd_skills if s.lower() in [us.lower() for us in user_skills]]
        gaps = [s for s in jd_skills if s.lower() not in [us.lower() for us in user_skills]]
        
        return matched, gaps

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
        
        print("[INFO] Performing comprehensive comparison...")
        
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
