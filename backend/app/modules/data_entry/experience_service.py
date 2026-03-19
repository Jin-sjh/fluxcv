"""
Experience Service
模块一：经历管理服务
负责经历的采集、结构化和管理
"""

from typing import List, Optional
from app.models import Experience, StarExperience
from app.database import Database
import uuid
from datetime import datetime

def generate_uuid():
    return str(uuid.uuid4())


class ExperienceService:
    """经历管理服务"""

    @staticmethod
    async def get_experiences(user_id: str) -> List[Experience]:
        """获取用户所有经历"""
        exp_data_list = await Database.get_experiences(user_id)
        experiences = []
        for exp in exp_data_list:
            if "refined_content" in exp and exp["refined_content"]:
                exp["star"] = exp.pop("refined_content")
            experiences.append(Experience(**exp))
        return experiences

    @staticmethod
    async def add_experience(user_id: str, experience: Experience) -> str:
        """添加新经历"""
        if not experience.id:
            experience.id = generate_uuid()
        
        exp_data = {
            "id": experience.id,
            "type": experience.type,
            "company": experience.company,
            "role": experience.role,
            "time": experience.time,
            "raw_input": experience.raw_input,
            "description": experience.description,
            "star": experience.star.model_dump() if experience.star else None,
            "tags": experience.tags,
        }
        
        await Database.add_experience(user_id, experience.id, exp_data)
        return experience.id

    @staticmethod
    async def update_experience(user_id: str, experience: Experience) -> bool:
        """更新经历"""
        exp_data = {
            "id": experience.id,
            "type": experience.type,
            "company": experience.company,
            "role": experience.role,
            "time": experience.time,
            "raw_input": experience.raw_input,
            "description": experience.description,
            "star": experience.star.model_dump() if experience.star else None,
            "tags": experience.tags,
        }
        
        return await Database.update_experience(user_id, experience.id, exp_data)

    @staticmethod
    async def delete_experience(user_id: str, experience_id: str) -> bool:
        """删除经历"""
        return await Database.delete_experience(user_id, experience_id)

    @staticmethod
    async def structure_experience(raw_input: str) -> StarExperience:
        """将原始描述结构化（AI处理）"""
        from app.services.llm_service import create_instructor_response_async
        
        prompt = f"""将以下经历描述转换为 STAR 结构：

原始描述：
{raw_input}

请输出 JSON 格式，包含以下字段：
- situation: 背景/情境
- task: 任务/目标
- action: 行动/措施
- result: 结果/成果
- tags: 相关技能标签（3-5个）
"""
        
        return await create_instructor_response_async(
            response_model=StarExperience,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
