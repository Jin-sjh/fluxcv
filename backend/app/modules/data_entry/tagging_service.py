"""
Tagging Service
模块一：智能标签服务
负责技能标签的提取和管理
"""

from typing import List
from app.models import Experience, UserProfile


class TaggingService:
    """智能标签服务"""

    @staticmethod
    def extract_tags_from_experience(experience: Experience) -> List[str]:
        """从经历中提取标签"""
        tags = set(experience.tags) if experience.tags else set()
        
        if experience.refined_content:
            tags.update(experience.refined_content.tags)
        
        if experience.raw_input:
            common_skills = [
                "Python", "Java", "JavaScript", "React", "Vue", "Node.js",
                "数据分析", "SQL", "Excel", "项目管理", "产品设计",
                "用户调研", "活动策划", "社群运营", "内容运营",
                "沟通能力", "团队协作", "执行力", "学习能力",
            ]
            for skill in common_skills:
                if skill in experience.raw_input:
                    tags.add(skill)
        
        return list(tags)

    @staticmethod
    def aggregate_user_skills(profile: UserProfile) -> List[str]:
        """聚合用户所有技能标签"""
        all_skills = set(profile.skills) if profile.skills else set()
        
        for exp in profile.experiences:
            tags = TaggingService.extract_tags_from_experience(exp)
            all_skills.update(tags)
        
        return list(all_skills)
