"""
Resume Generation Module
模块二：JD匹配与简历生成
以 JD 为核心，生成双匹配简历
"""

from .jd_parser import JDParser
from .matcher import Matcher
from .enhanced_matcher import EnhancedMatcher
from .generator import ResumeGenerator
from .gap_filler import GapFiller

__all__ = [
    "JDParser",
    "Matcher",
    "EnhancedMatcher",
    "ResumeGenerator",
    "GapFiller",
]
