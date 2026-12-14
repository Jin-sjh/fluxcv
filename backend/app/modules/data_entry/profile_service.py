"""
Profile Service
模块一：用户档案管理服务
"""

from typing import Any, Dict, Optional, List

from pydantic import TypeAdapter, ValidationError
from app.models import UserProfile, BasicInfo, Education, Experience, StarExperience
from app.database import Database, PROFILE_EXTRA_KEYS
from app.utils import get_logger
from datetime import datetime

logger = get_logger(__name__)


def _read_extra_fields(user_id: str, profile_data: dict) -> Dict[str, Any]:
    """Read the fields added by change resume-structure; a missing or invalid value falls back to empty."""
    values: Dict[str, Any] = {}
    for key in PROFILE_EXTRA_KEYS:
        if key not in profile_data:
            continue
        annotation = UserProfile.model_fields[key].annotation
        try:
            values[key] = TypeAdapter(annotation).validate_python(profile_data[key])
        except ValidationError:
            logger.warning(f"Ignoring invalid profile field {key!r} for user {user_id}")
    return values


class ProfileService:
    """用户档案管理服务"""

    @staticmethod
    async def get_profile(user_id: str) -> Optional[UserProfile]:
        """获取用户档案"""
        profile_data = await Database.get_profile(user_id)
        
        if profile_data:
            exp_data_list = await Database.get_experiences(user_id)
            experiences = []
            for exp in exp_data_list:
                try:
                    if "refined_content" in exp and exp["refined_content"]:
                        exp["star"] = exp.pop("refined_content")
                    if "star" in exp and isinstance(exp["star"], dict):
                        exp["star"] = StarExperience(**exp["star"])
                    experiences.append(Experience(**exp))
                except Exception as e:
                    logger.error(f"Error parsing experience for user {user_id}: {e}")
                    continue
            
            try:
                education = [Education(**edu) for edu in profile_data.get("education", [])]
            except Exception as e:
                logger.error(f"Error parsing education for user {user_id}: {e}")
                education = []
            
            return UserProfile(
                user_id=user_id,
                basic_info=BasicInfo(
                    name=profile_data.get("name", ""),
                    phone=profile_data.get("phone", ""),
                    email=profile_data.get("email", ""),
                ),
                education=education,
                experiences=experiences,
                skills=profile_data.get("skills", []),
                honors=profile_data.get("honors", []),
                created_at=profile_data.get("created_at"),
                updated_at=profile_data.get("updated_at"),
                **_read_extra_fields(user_id, profile_data),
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
            "honors": profile.honors,
            "updated_at": datetime.now().isoformat(),
        }
        
        if profile.created_at:
            profile_data["created_at"] = profile.created_at
        
        return await Database.create_or_update_profile(user_id, profile_data)
