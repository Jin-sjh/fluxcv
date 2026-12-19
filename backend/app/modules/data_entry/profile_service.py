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


def _text_or_empty(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _optional_text(value: Any) -> Optional[str]:
    return value if isinstance(value, str) else None


def _string_list(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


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
            
            education_data = profile_data.get("education")
            if isinstance(education_data, list):
                try:
                    education = [_parse_education(user_id, edu) for edu in education_data]
                except Exception as e:
                    logger.error(f"Error parsing education for user {user_id}: {e}")
                    education = []
            else:
                education = []
            
            return UserProfile(
                user_id=user_id,
                basic_info=BasicInfo(
                    name=_text_or_empty(profile_data.get("name")),
                    phone=_text_or_empty(profile_data.get("phone")),
                    email=_text_or_empty(profile_data.get("email")),
                ),
                education=education,
                experiences=experiences,
                skills=_string_list(profile_data.get("skills")),
                honors=_string_list(profile_data.get("honors")),
                created_at=_optional_text(profile_data.get("created_at")),
                updated_at=_optional_text(profile_data.get("updated_at")),
                **_read_extra_fields(user_id, profile_data),
            )
        
        return UserProfile(user_id=user_id)

    @staticmethod
    async def update_profile(user_id: str, profile: UserProfile, fields_sent: Optional[set] = None) -> bool:
        """更新用户档案。

        fields_sent 是请求体里出现过的顶层字段；没出现的字段沿用内存里的原值。
        为 None 时视为全部字段都发了（整体替换）。
        """
        sent = set(UserProfile.model_fields) if fields_sent is None else set(fields_sent)
        existing = await Database.get_profile(user_id) or {}

        if "basic_info" in sent:
            basic = profile.basic_info.model_dump()
        else:
            basic = {k: existing.get(k) or "" for k in ("name", "phone", "email")}

        profile_data: Dict[str, Any] = {
            **basic,
            "education": (
                _merge_education(profile.education, existing.get("education") if isinstance(existing.get("education"), list) else [])
                if "education" in sent else _kept(existing, "education")
            ),
            "skills": profile.skills if "skills" in sent else _kept(existing, "skills"),
            "honors": profile.honors if "honors" in sent else _kept(existing, "honors"),
            "updated_at": datetime.now().isoformat(),
        }
        for key in PROFILE_EXTRA_KEYS:
            if key in sent:
                profile_data[key] = TypeAdapter(UserProfile.model_fields[key].annotation).dump_python(
                    getattr(profile, key), mode="json")
            elif key in existing:
                profile_data[key] = existing[key]

        created_at = profile.created_at or existing.get("created_at")
        if created_at:
            profile_data["created_at"] = created_at

        return await Database.create_or_update_profile(user_id, profile_data)


_EDU_KEEP = ("courses", "ranking")


def _parse_education(user_id: str, edu: dict) -> Education:
    """A bad courses/ranking value only empties that value; other errors keep the old whole-list behaviour."""
    try:
        return Education(**edu)
    except ValidationError:
        if not isinstance(edu, dict) or not any(k in edu for k in _EDU_KEEP):
            raise
        cleaned = dict(edu)
        for key in _EDU_KEEP:
            if key in cleaned:
                try:
                    TypeAdapter(Education.model_fields[key].annotation).validate_python(cleaned[key])
                except ValidationError:
                    logger.warning(f"Ignoring invalid education {key!r} for user {user_id}")
                    del cleaned[key]
        return Education(**cleaned)


def _kept(existing: dict, key: str) -> Any:
    """The stored value of a field that was not sent; copied if it is a list, otherwise kept as-is."""
    value = existing.get(key)
    if value is None:
        return []
    return list(value) if isinstance(value, list) else value


def _merge_education(entries: List[Education], old_entries: List[dict]) -> List[dict]:
    """Entries that omit courses/ranking take them from the first unused old entry with the same
    school, major and degree; each old entry is used at most once, and blank entries never match."""
    used = set()
    merged = []
    for entry in entries:
        data = entry.model_dump()
        missing = [k for k in _EDU_KEEP if k not in entry.model_fields_set]
        key = (entry.school, entry.major, entry.degree)
        if missing and any(key):
            for i, old in enumerate(old_entries):
                if i in used or not isinstance(old, dict):
                    continue
                if (old.get("school", ""), old.get("major", ""), old.get("degree", "")) == key:
                    used.add(i)
                    for k in missing:
                        if k in old:
                            data[k] = old[k]
                    break
        merged.append(data)
    return merged
