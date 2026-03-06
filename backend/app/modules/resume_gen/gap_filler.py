"""
Gap Filler
模块二：Gap 填补系统
识别差距并启发用户补充
"""

from typing import List
from app.models import UserProfile, Experience, StarExperience


class GapFiller:
    """Gap 填补系统"""

    @staticmethod
    def identify_gaps(
        profile: UserProfile,
        jd_skills: List[str]
    ) -> List[str]:
        """识别技能差距"""
        user_skills = set(profile.skills)
        for exp in profile.experiences:
            user_skills.update(exp.tags)
        
        gaps = []
        user_skills_lower = [s.lower() for s in user_skills]
        
        for skill in jd_skills:
            if skill.lower() not in user_skills_lower:
                gaps.append(skill)
        
        return gaps[:5]

    @staticmethod
    def generate_heuristic_questions(gap_skill: str) -> List[str]:
        """生成启发式问题"""
        question_templates = {
            "数据分析": [
                "你做项目时用过 Excel 处理过数据吗？",
                "有没有统计过活动参与人数、转化率？",
                "用数据说服过别人吗？",
            ],
            "SQL": [
                "有没有从数据库里查过数据？",
                "做过简单的数据筛选或统计吗？",
            ],
            "项目管理": [
                "有没有带领过小组完成任务？",
                "协调过多方资源吗？",
            ],
            "用户调研": [
                "有没有采访过用户或收集过反馈？",
                "做过问卷调查吗？",
            ],
        }
        
        for key, questions in question_templates.items():
            if key in gap_skill:
                return questions
        
        return [
            f"你做过和 {gap_skill} 相关的事情吗？",
            "有没有类似的经历可以分享？",
            "在学校或实习中接触过相关内容吗？",
        ]

    @staticmethod
    async def fill_gap(
        user_id: str,
        gap_skill: str,
        user_input: str
    ) -> StarExperience:
        """填补 Gap，提取 STAR 结构"""
        from app.services.llm_service import create_instructor_response_async
        
        print(f"[INFO] Filling gap for skill: {gap_skill}")
        
        return await create_instructor_response_async(
            response_model=StarExperience,
            messages=[{
                "role": "system",
                "content": f"用户需要补充 '{gap_skill}' 相关的经历。请从用户的描述中提取 STAR 结构。请以JSON格式输出，包含以下字段：situation, task, action, result, tags。"
            }, {
                "role": "user",
                "content": user_input
            }],
            temperature=0.2,
        )
