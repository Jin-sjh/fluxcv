"""
Data Entry Module
模块一：数据录入系统
负责求职者资料的录入、管理和结构化
"""

from .profile_service import ProfileService
from .experience_service import ExperienceService
from .tagging_service import TaggingService

__all__ = [
    "ProfileService",
    "ExperienceService",
    "TaggingService",
]
