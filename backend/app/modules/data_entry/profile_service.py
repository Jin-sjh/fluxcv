"""
Profile Service
模块一：用户档案管理服务
"""

from typing import Optional
from app.models import UserProfile, BasicInfo, Education
from app.database import Database


class ProfileService:
    """用户档案管理服务"""

    @staticmethod
    async def get_profile(user_id: str) -> Optional[UserProfile]:
        """获取用户档案"""
        profile_data = await Database.get_profile(user_id)
        
        if profile_data:
            experiences = await Database.get_experiences(user_id)
            return UserProfile(
                user_id=user_id,
                basic_info=BasicInfo(
                    name=profile_data.get("name", ""),
                    phone=profile_data.get("phone", ""),
                    email=profile_data.get("email", ""),
                ),
                education=[Education(**edu) for edu in profile_data.get("education", [])],
                experiences=[],
                skills=profile_data.get("skills", []),
            )
        
        return UserProfile(user_id=user_id)

    @staticmethod
    async def update_profile(user_id: str, profile: UserProfile) -> bool:
        """更新用户档案"""
        profile_data = {
            "name": profile.basic_info.name,
            "phone": profile.basic_info.phone,
            "email": profile.basic_info.email,
            "education": [edu.model_dump() for edu in profile.education],
            "skills": profile.skills,
        }
        
        return await Database.create_or_update_profile(user_id, profile_data)
