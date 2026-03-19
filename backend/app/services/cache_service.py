"""
Cache Service
简单的内存缓存服务，用于缓存匹配结果
"""

from typing import Optional, Any, Dict
from datetime import datetime, timedelta
import hashlib
import json


class CacheItem:
    def __init__(self, value: Any, ttl_seconds: int = 3600):
        self.value = value
        self.expires_at = datetime.now() + timedelta(seconds=ttl_seconds)
    
    def is_expired(self) -> bool:
        return datetime.now() > self.expires_at


class MatchCache:
    _instance = None
    _cache: Dict[str, CacheItem] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @staticmethod
    def _generate_key(jd_text: str, user_id: str) -> str:
        content = f"{user_id}:{jd_text}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def get_jd_analysis(self, jd_text: str) -> Optional[Any]:
        key = f"jd_analysis:{self._generate_key(jd_text, '')}"
        item = self._cache.get(key)
        if item and not item.is_expired():
            return item.value
        return None
    
    def set_jd_analysis(self, jd_text: str, result: Any, ttl: int = 1800) -> None:
        key = f"jd_analysis:{self._generate_key(jd_text, '')}"
        self._cache[key] = CacheItem(result, ttl)
    
    def get_match_result(self, user_id: str, jd_text: str) -> Optional[Any]:
        key = f"match:{self._generate_key(jd_text, user_id)}"
        item = self._cache.get(key)
        if item and not item.is_expired():
            return item.value
        return None
    
    def set_match_result(self, user_id: str, jd_text: str, result: Any, ttl: int = 1800) -> None:
        key = f"match:{self._generate_key(jd_text, user_id)}"
        self._cache[key] = CacheItem(result, ttl)
    
    def clear_expired(self) -> int:
        expired_keys = [k for k, v in self._cache.items() if v.is_expired()]
        for key in expired_keys:
            del self._cache[key]
        return len(expired_keys)
    
    def clear_all(self) -> None:
        self._cache.clear()


match_cache = MatchCache()
