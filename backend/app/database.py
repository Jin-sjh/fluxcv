"""
Database Module
Supports both in-memory storage (development) and Supabase (production)
Also supports file-based persistence for local development
"""

import os
import re
import json
import shutil
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pathlib import Path

from app.config import settings
from app.exceptions import PointLibraryException
from app.utils import get_logger

logger = get_logger(__name__)

supabase = None

if settings.has_supabase:
    try:
        from supabase import create_client
        supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
        logger.info("Supabase client initialized")
    except ImportError as e:
        logger.warning(f"Failed to initialize Supabase (import error): {e}")
        logger.warning("Using file-based storage instead")
        supabase = None
    except Exception as e:
        logger.warning(f"Failed to initialize Supabase: {e}")
        supabase = None
else:
    logger.info("Supabase credentials not found, using file-based storage")

DATA_DIR = settings.DATA_DIR
DATA_DIR.mkdir(exist_ok=True)

# Profile fields added by change resume-structure, stored under user_profile as-is.
PROFILE_EXTRA_KEYS = ("job_intention", "certificates", "self_evaluation", "default_scenario")

_memory_storage: Dict[str, Any] = {
    "profiles": {},
    "experiences": {},
    "chat_sessions": {}
}


def _load_from_file(filename: str) -> dict:
    """Load data from JSON file"""
    filepath = DATA_DIR / filename
    if filepath.exists():
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading {filename}: {e}")
    return {}


def _save_to_file(filename: str, data: dict):
    """Save data to JSON file"""
    if not isinstance(data, dict):
        logger.warning(f"_save_to_file called with non-dict data for {filename}: {type(data)}")
        return
    filepath = DATA_DIR / filename
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error saving {filename}: {e}")


def _save_user_data(user_id: str, profile_data: dict = None, experiences: dict = None):
    """Save user data to user_*.json file"""
    filepath = _legacy_user_path(user_id)
    
    existing_data = {}
    if filepath.exists():
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                existing_data = loaded
        except Exception as e:
            logger.error(f"Error loading existing user data: {e}")
    
    if not isinstance(existing_data.get("user_profile"), dict):
        existing_data["user_profile"] = {}
    user_profile = existing_data["user_profile"]
    
    if profile_data and isinstance(profile_data, dict):
        existing_data["user_id"] = user_id
        user_profile["user_id"] = user_id
        user_profile["basic_info"] = {
            "name": profile_data.get("name", ""),
            "phone": profile_data.get("phone", ""),
            "email": profile_data.get("email", "")
        }
        user_profile["education"] = profile_data.get("education", [])
        user_profile["skills"] = profile_data.get("skills", [])
        user_profile["honors"] = profile_data.get("honors", [])
        for key in PROFILE_EXTRA_KEYS:
            if key in profile_data:
                user_profile[key] = profile_data[key]
    
    if experiences is not None and isinstance(experiences, dict):
        user_profile["experiences"] = list(experiences.values())
    
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error saving user data: {e}")


def _load_all_data():
    """Load all data from files into memory"""
    global _memory_storage
    
    profiles = {}
    experiences = {}
    
    for json_file in DATA_DIR.glob("user_*.json"):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                user_data = json.load(f)
                user_id = user_data.get("user_id")
                if user_id:
                    try:
                        expected_name = _legacy_user_path(user_id).name
                    except PointLibraryException:
                        logger.warning(f"Skipping {json_file.name}: invalid user id {user_id!r}")
                        continue
                    if json_file.name != expected_name:
                        logger.warning(f"Skipping {json_file.name}: file name does not match user id {user_id!r}")
                        continue
                    user_profile = user_data.get("user_profile")
                    if not isinstance(user_profile, dict):
                        user_profile = {}
                    basic_info = user_profile.get("basic_info")
                    if not isinstance(basic_info, dict):
                        basic_info = {}
                    
                    profiles[user_id] = {
                        "user_id": user_id,
                        "name": basic_info.get("name"),
                        "phone": basic_info.get("phone"),
                        "email": basic_info.get("email"),
                        "education": user_profile.get("education", []),
                        "skills": user_profile.get("skills", []),
                        "honors": user_profile.get("honors", []),
                    }
                    for key in PROFILE_EXTRA_KEYS:
                        if key in user_profile:
                            profiles[user_id][key] = user_profile[key]
                    
                    user_experiences = user_profile.get("experiences", [])
                    if user_experiences:
                        experiences[user_id] = {}
                        for idx, exp in enumerate(user_experiences):
                            exp_id = exp.get("id") or f"exp_{idx}"
                            experiences[user_id][exp_id] = exp
        except Exception as e:
            logger.error(f"Error loading {json_file}: {e}")
    
    _memory_storage["profiles"] = profiles
    _memory_storage["experiences"] = experiences
    
    chat_sessions = _load_from_file("chat_sessions.json")
    if isinstance(chat_sessions, dict):
        _memory_storage["chat_sessions"] = chat_sessions
    else:
        _memory_storage["chat_sessions"] = {}
    
    logger.info(f"Loaded {len(profiles)} profiles from data files")


_load_all_data()


USER_ID_MAX_CHARS = 64
_USER_ID_PATTERN = re.compile(rf"^[A-Za-z0-9_-]{{1,{USER_ID_MAX_CHARS}}}$")
_UPPER_LETTER_PATTERN = re.compile(r"[A-Z]")
POINT_LIBRARY_DIR_NAME = "point_library"
RESUMES_DIR_NAME = "resumes"


def validate_user_id(user_id: str) -> str:
    """Only safe characters may become part of a point library file name."""
    if not isinstance(user_id, str) or not _USER_ID_PATTERN.fullmatch(user_id):
        raise PointLibraryException(
            message="Invalid user id",
            code="INVALID_USER_ID",
            status_code=400,
            details={"user_id": str(user_id)[:USER_ID_MAX_CHARS]},
        )
    return user_id


def _encoded_user_id(user_id: str) -> str:
    """Escape upper-case letters so ids differing only in case get different files on case-insensitive filesystems."""
    validated = validate_user_id(user_id)
    return _UPPER_LETTER_PATTERN.sub(lambda match: f"%{ord(match.group()):02X}", validated)


def _point_library_path(user_id: str) -> Path:
    return DATA_DIR / POINT_LIBRARY_DIR_NAME / f"{_encoded_user_id(user_id)}.json"


def _resumes_path(user_id: str) -> Path:
    return DATA_DIR / RESUMES_DIR_NAME / f"{_encoded_user_id(user_id)}.json"


def _legacy_user_path(user_id: str) -> Path:
    encoded = _encoded_user_id(user_id)
    filename = f"{encoded}.json" if user_id.startswith("user_") else f"user_{encoded}.json"
    return DATA_DIR / filename


def _atomic_write_json(filepath: Path, data: dict) -> None:
    """Write to a temp file in the same folder, then replace, so a crash never leaves a half-written file."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = filepath.with_name(filepath.name + ".tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, filepath)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


class Database:
    """Database abstraction layer"""

    # Point library: one file per user under DATA_DIR/point_library/.
    # These are synchronous on purpose: callers do read-modify-write with no await in between.

    @staticmethod
    def load_point_library(user_id: str) -> Optional[dict]:
        """Load a user's point library, or None if the user has none yet"""
        filepath = _point_library_path(user_id)
        if not filepath.exists():
            return None
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def save_point_library(user_id: str, data: dict) -> None:
        """Atomically replace a user's point library file"""
        _atomic_write_json(_point_library_path(user_id), data)

    @staticmethod
    def backup_point_library(user_id: str) -> Optional[str]:
        """Copy the user's point library file into the backups folder before a migration.

        Returns the backup file name, or None when the user has no point library file.
        Raises OSError when the copy fails; the caller must then not write anything.
        """
        source = _point_library_path(user_id)
        if not source.exists():
            return None
        folder = source.parent / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        target = folder / f"{source.stem}-{stamp}.json"
        shutil.copyfile(source, target)
        return target.name

    @staticmethod
    def delete_point_library(user_id: str) -> bool:
        """Delete a user's point library file; False if there was none"""
        filepath = _point_library_path(user_id)
        if filepath.exists():
            filepath.unlink()
            return True
        return False
    
    # Resume snapshots: one file per user under DATA_DIR/resumes/, written the same way as the point library.

    @staticmethod
    def load_resumes(user_id: str) -> Optional[dict]:
        """Load a user's resume snapshot file, or None if the user has none yet"""
        filepath = _resumes_path(user_id)
        if not filepath.exists():
            return None
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def save_resumes(user_id: str, data: dict) -> None:
        """Atomically replace a user's resume snapshot file"""
        _atomic_write_json(_resumes_path(user_id), data)

    @staticmethod
    def delete_resumes(user_id: str) -> bool:
        """Delete a user's resume snapshot file; False if there was none"""
        filepath = _resumes_path(user_id)
        if filepath.exists():
            filepath.unlink()
            return True
        return False

    @staticmethod
    async def get_all_profiles() -> List[dict]:
        """Get all user profiles"""
        if not isinstance(_memory_storage.get("profiles"), dict):
            _memory_storage["profiles"] = {}
        return [
            {"user_id": user_id}
            for user_id in _memory_storage["profiles"].keys()
        ]
    
    @staticmethod
    async def get_profile(user_id: str) -> Optional[dict]:
        """Get user profile"""
        if not isinstance(_memory_storage.get("profiles"), dict):
            _memory_storage["profiles"] = {}
        if user_id in _memory_storage["profiles"]:
            return _memory_storage["profiles"][user_id]
        return None
    
    @staticmethod
    async def create_or_update_profile(user_id: str, profile_data: dict) -> bool:
        """Create or update user profile"""
        if not isinstance(_memory_storage.get("profiles"), dict):
            _memory_storage["profiles"] = {}
        _memory_storage["profiles"][user_id] = {
            "user_id": user_id,
            **profile_data
        }
        _save_user_data(user_id, profile_data)
        return True
    
    @staticmethod
    async def get_experiences(user_id: str) -> List[dict]:
        """Get user experiences"""
        if not isinstance(_memory_storage.get("experiences"), dict):
            _memory_storage["experiences"] = {}
        if user_id in _memory_storage["experiences"]:
            return list(_memory_storage["experiences"][user_id].values())
        return []
    
    @staticmethod
    async def add_experience(user_id: str, experience_id: str, experience_data: dict) -> bool:
        """Add experience to user profile"""
        if not isinstance(_memory_storage.get("experiences"), dict):
            _memory_storage["experiences"] = {}
        if user_id not in _memory_storage["experiences"]:
            _memory_storage["experiences"][user_id] = {}
        
        _memory_storage["experiences"][user_id][experience_id] = {
            "id": experience_id,
            **experience_data
        }
        
        _save_user_data(user_id, experiences=_memory_storage["experiences"][user_id])
        return True
    
    @staticmethod
    async def update_experience(user_id: str, experience_id: str, experience_data: dict) -> bool:
        """Update experience in user profile"""
        if not isinstance(_memory_storage.get("experiences"), dict):
            _memory_storage["experiences"] = {}
        if user_id not in _memory_storage["experiences"]:
            return False
        if experience_id not in _memory_storage["experiences"][user_id]:
            return False
        
        _memory_storage["experiences"][user_id][experience_id] = {
            "id": experience_id,
            **experience_data
        }
        
        _save_user_data(user_id, experiences=_memory_storage["experiences"][user_id])
        return True

    @staticmethod
    async def delete_experience(user_id: str, experience_id: str) -> bool:
        """Delete experience from user profile"""
        if not isinstance(_memory_storage.get("experiences"), dict):
            _memory_storage["experiences"] = {}
        if user_id in _memory_storage["experiences"]:
            if experience_id in _memory_storage["experiences"][user_id]:
                del _memory_storage["experiences"][user_id][experience_id]
                _save_user_data(user_id, experiences=_memory_storage["experiences"][user_id])
                return True
        return False
    
    @staticmethod
    async def delete_user(user_id: str) -> bool:
        """Delete user and all associated data"""
        import traceback
        try:
            validate_user_id(user_id)
        except PointLibraryException:
            # 非法 id 不触碰任何文件（I-010），与既有行为一致地视为无事可做
            logger.warning(f"delete_user ignored invalid user id: {user_id!r}")
            return True
        logger.info(f"delete_user called for {user_id}")
        
        # Check and fix profiles
        profiles = _memory_storage.get("profiles")
        logger.info(f"profiles type: {type(profiles)}")
        if not isinstance(profiles, dict):
            logger.warning(f"profiles is not dict, resetting: {profiles}")
            _memory_storage["profiles"] = {}
        
        # Check and fix experiences
        experiences = _memory_storage.get("experiences")
        logger.info(f"experiences type: {type(experiences)}")
        if not isinstance(experiences, dict):
            logger.warning(f"experiences is not dict, resetting: {experiences}")
            _memory_storage["experiences"] = {}
        
        try:
            if user_id in _memory_storage["profiles"]:
                del _memory_storage["profiles"][user_id]
            
            if user_id in _memory_storage["experiences"]:
                del _memory_storage["experiences"][user_id]
        except Exception as e:
            logger.error(f"Error during deletion: {e}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            raise
        
        filepath = _legacy_user_path(user_id)
        if filepath.exists():
            try:
                filepath.unlink()
            except Exception as e:
                logger.error(f"Error deleting user file: {e}")

        # Also delete the user's point library, but only for an id that is safe in a file name.
        try:
            Database.delete_point_library(user_id)
        except PointLibraryException:
            logger.warning(f"Skipped point library deletion for invalid user id: {user_id!r}")
        except OSError as e:
            logger.error(f"Error deleting point library for {user_id}: {e}")

        # Resume snapshots belong to the user too. Its own try: a failed point library deletion must not skip it.
        try:
            Database.delete_resumes(user_id)
        except PointLibraryException:
            logger.warning(f"Skipped resume deletion for invalid user id: {user_id!r}")
        except OSError as e:
            logger.error(f"Error deleting resumes for {user_id}: {e}")

        return True
    
    @staticmethod
    async def get_chat_session(session_id: str) -> Optional[dict]:
        """Get chat session"""
        if not isinstance(_memory_storage.get("chat_sessions"), dict):
            _memory_storage["chat_sessions"] = {}
        if session_id in _memory_storage["chat_sessions"]:
            return _memory_storage["chat_sessions"][session_id]
        return None
    
    @staticmethod
    async def save_chat_session(session_id: str, session_data: dict) -> bool:
        """Save chat session"""
        if not isinstance(_memory_storage.get("chat_sessions"), dict):
            _memory_storage["chat_sessions"] = {}
        _memory_storage["chat_sessions"][session_id] = session_data
        _save_to_file("chat_sessions.json", _memory_storage["chat_sessions"])
        return True
