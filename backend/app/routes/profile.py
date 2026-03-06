"""
Profile API Routes
Handles user profile management
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()

# Simple models
class BasicInfo(BaseModel):
    name: str = ""
    phone: str = ""
    email: str = ""

class Education(BaseModel):
    school: str = ""
    major: str = ""
    degree: str = ""
    time: str = ""
    gpa: Optional[str] = None

class StarExperience(BaseModel):
    situation: str = ""
    task: str = ""
    action: str = ""
    result: str = ""

class Experience(BaseModel):
    id: str = ""
    type: str = ""
    company: str = ""
    role: str = ""
    time: str = ""
    raw_input: str = ""
    description: str = ""
    refined_content: Optional[StarExperience] = None
    tags: List[str] = []

class UserProfile(BaseModel):
    user_id: str
    basic_info: BasicInfo
    education: List[Education] = []
    experiences: List[Experience] = []
    honors: List[str] = []
    skills: List[str] = []
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


@router.get("/profile/{user_id}")
async def get_user_profile(user_id: str):
    """Get user profile"""
    from app.database import Database
    
    profile_data = await Database.get_profile(user_id)
    experiences = await Database.get_experiences(user_id)
    
    if profile_data:
        return {
            "user_id": user_id,
            "basic_info": {
                "name": profile_data.get("name", ""),
                "phone": profile_data.get("phone", ""),
                "email": profile_data.get("email", ""),
            },
            "education": profile_data.get("education", []),
            "experiences": experiences,
            "honors": profile_data.get("honors", []),
            "skills": profile_data.get("skills", []),
        }
    
    return {
        "user_id": user_id,
        "basic_info": {"name": "", "phone": "", "email": ""},
        "education": [],
        "experiences": [],
        "honors": [],
        "skills": [],
    }


async def get_profile(user_id: str) -> UserProfile:
    """Get user profile as UserProfile model (for internal use)"""
    from app.database import Database
    
    profile_data = await Database.get_profile(user_id)
    experiences_data = await Database.get_experiences(user_id)
    
    experiences = []
    if experiences_data:
        for exp in experiences_data:
            # 处理 star/refined_content 字段 - 数据库中存储的是 refined_content
            refined_data = exp.get("refined_content") or exp.get("star")
            refined_content = None
            if refined_data and isinstance(refined_data, dict):
                refined_content = StarExperience(
                    situation=refined_data.get("situation", ""),
                    task=refined_data.get("task", ""),
                    action=refined_data.get("action", ""),
                    result=refined_data.get("result", ""),
                )
            
            experiences.append(Experience(
                id=exp.get("id", ""),
                type=exp.get("type", ""),
                company=exp.get("company", ""),
                role=exp.get("role", ""),
                time=exp.get("time", ""),
                raw_input=exp.get("raw_input", ""),
                description=exp.get("description", ""),
                refined_content=refined_content,
                tags=exp.get("tags", []),
            ))
    
    if profile_data:
        return UserProfile(
            user_id=user_id,
            basic_info=BasicInfo(
                name=profile_data.get("name", ""),
                phone=profile_data.get("phone", ""),
                email=profile_data.get("email", ""),
            ),
            education=[Education(**edu) for edu in profile_data.get("education", [])],
            experiences=experiences,
            honors=profile_data.get("honors", []),
            skills=profile_data.get("skills", []),
        )
    
    return UserProfile(
        user_id=user_id,
        basic_info=BasicInfo(),
        education=[],
        experiences=[],
        honors=[],
        skills=[],
    )


@router.get("/profiles")
async def get_all_profiles():
    """Get all user profiles"""
    from app.database import Database, _memory_storage
    
    all_profiles = []
    profiles = _memory_storage.get("profiles", {})
    experiences = _memory_storage.get("experiences", {})
    
    if not isinstance(profiles, dict):
        profiles = {}
    if not isinstance(experiences, dict):
        experiences = {}
    
    for user_id, profile_data in profiles.items():
        if isinstance(profile_data, dict):
            all_profiles.append({
                "user_id": user_id,
                "name": profile_data.get("name", ""),
                "phone": profile_data.get("phone", ""),
                "email": profile_data.get("email", ""),
                "exp_count": len(experiences.get(user_id, {})) if isinstance(experiences.get(user_id, {}), dict) else 0,
                "edu_count": len(profile_data.get("education", [])),
                "honor_count": len(profile_data.get("honors", [])),
                "has_data": bool(profile_data.get("name") or experiences.get(user_id)),
            })
    
    return {"users": all_profiles}


@router.post("/profile/{user_id}")
async def update_profile(user_id: str, profile: UserProfile):
    """Update user profile"""
    from app.database import Database
    
    profile_data = {
        "name": profile.basic_info.name,
        "phone": profile.basic_info.phone,
        "email": profile.basic_info.email,
        "education": [edu.model_dump() for edu in profile.education],
        "skills": profile.skills,
    }
    
    await Database.create_or_update_profile(user_id, profile_data)
    
    return {"success": True, "user_id": user_id}


@router.post("/profile/{user_id}/experiences")
async def add_experience(user_id: str, experience: Experience):
    """Add experience to user profile"""
    from app.database import Database
    
    exp_data = {
        "type": experience.type,
        "company": experience.company,
        "role": experience.role,
        "time": experience.time,
        "raw_input": experience.raw_input,
        "description": experience.description,
        "tags": experience.tags,
    }
    
    await Database.add_experience(user_id, experience.id, exp_data)
    
    return {"success": True, "experience_id": experience.id}


@router.delete("/profile/{user_id}/experiences/{experience_id}")
async def delete_experience(user_id: str, experience_id: str):
    """Delete experience from user profile"""
    from app.database import Database
    
    await Database.delete_experience(user_id, experience_id)
    
    return {"success": True}


@router.delete("/profile/{user_id}")
async def delete_user_profile(user_id: str):
    """Delete a user and all associated data"""
    from app.database import Database
    
    try:
        success = await Database.delete_user(user_id)
        return {"success": success, "message": "User deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting user: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to delete user: {str(e)}")
